"""API route handlers for patients."""

import base64
import json
import time
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Path
from sqlalchemy.orm import Session

from app.database import get_db
from app.logging_config import get_logger
from app.models import Patient
from app.schemas import (
    PatientCreate, PatientUpdate, PatientResponse,
    PaginatedResponse
)
from app.metrics import (
    patient_operations, db_query_duration, active_patients,
    patient_search_operations, pagination_cursor_requests, operation_errors
)

logger = get_logger(__name__)
router = APIRouter(prefix="/api/v1/patients", tags=["Patients"])


@router.get("", response_model=PaginatedResponse)
async def list_patients(
        cursor: Optional[str] = Query(None, description="Cursor for pagination"),
        limit: int = Query(20, ge=1, le=100, description="Number of patients per page"),
        sort: Optional[str] = Query(None, pattern=r"^[a-zA-Z_]+:(asc|desc)$", description="Sort field and direction"),
        search: Optional[str] = Query(None, description="Search term for patient names"),
        db: Session = Depends(get_db)
):
    """List all patients with pagination and sorting."""

    logger.info("Listing patients", cursor=cursor, limit=limit, sort=sort, search=search)
    patient_operations.labels(operation='list').inc()

    if cursor:
        pagination_cursor_requests.inc()
    if search:
        patient_search_operations.inc()

    start_time = time.time()
    query = db.query(Patient)

    # Apply search filter
    if search:
        search_term = f"%{search}%"
        logger.debug("Applying search filter", search_term=search_term)
        query = query.filter(
            (Patient.first_name.ilike(search_term))
            | (Patient.last_name.ilike(search_term))
            | (Patient.medical_record_number.ilike(search_term))
        )

    # Apply sorting
    if sort:
        field, direction = sort.split(":")
        if hasattr(Patient, field):
            sort_column = getattr(Patient, field)
            logger.debug("Applying sort", field=field, direction=direction)
            if direction == "desc":
                query = query.order_by(sort_column.desc())
            else:
                query = query.order_by(sort_column.asc())
    else:
        logger.debug("Using default sort", sort_by="last_name, first_name")
        query = query.order_by(Patient.last_name.asc(), Patient.first_name.asc())

    # Apply cursor-based pagination
    if cursor:
        try:
            cursor_data = json.loads(base64.b64decode(cursor).decode())
            cursor_id = cursor_data.get("id")
            logger.debug("Decoded cursor", cursor_id=cursor_id)
            if cursor_id:
                query = query.filter(Patient.id > cursor_id)
        except Exception as e:
            logger.warning("Invalid cursor provided", error=str(e))

    # Get results
    patients = query.limit(limit + 1).all()
    db_query_duration.labels(query_type='patient_list').observe(time.time() - start_time)

    # Update active patients gauge
    total_count = db.query(Patient).count()
    active_patients.set(total_count)

    # Determine if there are more results
    has_more = len(patients) > limit
    if has_more:
        patients = patients[:limit]

    # Create next cursor
    next_cursor = None
    if has_more and patients:
        last_patient = patients[-1]
        cursor_data = {"id": str(last_patient.id)}
        next_cursor = base64.b64encode(json.dumps(cursor_data).encode()).decode()

    return PaginatedResponse(
        data=[PatientResponse.model_validate(patient) for patient in patients],
        pagination={
            "next_cursor": next_cursor,
            "has_more": has_more,
            "limit": limit
        }
    )


@router.get("/{patient_id}", response_model=PatientResponse)
async def get_patient(
        patient_id: uuid.UUID = Path(..., description="Patient ID"),
        db: Session = Depends(get_db)
):
    """Get a specific patient by ID."""

    logger.info("Getting patient", patient_id=str(patient_id))
    patient_operations.labels(operation='read').inc()

    start_time = time.time()
    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    db_query_duration.labels(query_type='patient_get').observe(time.time() - start_time)

    if not patient:
        operation_errors.labels(operation='patient_get', error_type='not_found').inc()
        raise HTTPException(status_code=404, detail="Patient not found")

    return PatientResponse.model_validate(patient)


@router.post("", response_model=PatientResponse)
async def create_patient(
        patient_data: PatientCreate,
        db: Session = Depends(get_db)
):
    """Create a new patient."""

    logger.info("Creating patient", mrn=patient_data.medical_record_number)
    patient_operations.labels(operation='create').inc()

    # Check if MRN already exists
    existing_patient = db.query(Patient).filter(
        Patient.medical_record_number == patient_data.medical_record_number
    ).first()

    if existing_patient:
        operation_errors.labels(operation='patient_create', error_type='duplicate').inc()
        raise HTTPException(
            status_code=400,
            detail="Patient with this medical record number already exists"
        )

    # Create a new patient
    patient = Patient(**patient_data.model_dump())
    db.add(patient)
    db.commit()
    db.refresh(patient)

    logger.info("Patient created successfully", patient_id=str(patient.id))

    return PatientResponse.model_validate(patient)


@router.put("/{patient_id}", response_model=PatientResponse)
async def update_patient(
        patient_id: uuid.UUID = Path(..., description="Patient ID"),
        patient_data: PatientUpdate = None,
        db: Session = Depends(get_db)
):
    """Update a patient."""

    logger.info("Updating patient", patient_id=str(patient_id))
    patient_operations.labels(operation='update').inc()

    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        operation_errors.labels(operation='patient_update', error_type='not_found').inc()
        raise HTTPException(status_code=404, detail="Patient not found")

    # Update fields
    update_data = patient_data.model_dump(exclude_unset=True)
    logger.debug("Updating patient fields", fields=list(update_data.keys()))
    for field, value in update_data.items():
        setattr(patient, field, value)

    db.commit()
    db.refresh(patient)

    logger.info("Patient updated successfully", patient_id=str(patient.id))

    return PatientResponse.model_validate(patient)


@router.delete("/{patient_id}")
async def delete_patient(
        patient_id: uuid.UUID = Path(..., description="Patient ID"),
        db: Session = Depends(get_db)
):
    """Delete a patient."""

    logger.info("Deleting patient", patient_id=str(patient_id))
    patient_operations.labels(operation='delete').inc()

    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        operation_errors.labels(operation='patient_delete', error_type='not_found').inc()
        raise HTTPException(status_code=404, detail="Patient not found")

    db.delete(patient)
    db.commit()

    logger.info("Patient deleted successfully", patient_id=str(patient_id))

    return {"message": "Patient deleted successfully"}

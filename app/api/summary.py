"""API route handlers for AI summary generation."""

import time
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Path
from sqlalchemy.orm import Session

from app.database import get_db
from app.logging_config import get_logger
from app.models import Patient, PatientNote
from app.schemas import PatientSummaryRequest, PatientSummaryResponse
from app.services.ai_service import ai_service
from app.metrics import ai_summary_requests, ai_summary_duration, operation_errors

logger = get_logger(__name__)
router = APIRouter(prefix="/api/v1", tags=["AI Summary"])


@router.get("/patients/{patient_id}/summary", response_model=PatientSummaryResponse)
async def generate_patient_summary(
        patient_id: uuid.UUID = Path(..., description="Patient ID"),
        audience: str = Query("clinical", pattern=r"^(clinical|family|insurance|emergency|specialist)$"),
        include_vitals: bool = Query(True),
        include_medications: bool = Query(True),
        include_diagnoses: bool = Query(True),
        max_length: int = Query(None, ge=100, le=2000),
        db: Session = Depends(get_db)
):
    """Generate a patient summary using AI."""

    logger.info("Generating patient summary", patient_id=str(patient_id), audience=audience)
    ai_summary_requests.labels(audience=audience).inc()

    # Get patient
    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        operation_errors.labels(operation='summary_generate', error_type='patient_not_found').inc()
        raise HTTPException(status_code=404, detail="Patient not found")

    # Get patient notes
    notes = db.query(PatientNote).filter(
        PatientNote.patient_id == patient_id
    ).order_by(PatientNote.encounter_date.desc()).all()

    if not notes:
        operation_errors.labels(operation='summary_generate', error_type='no_notes').inc()
        raise HTTPException(status_code=400, detail="No notes found for this patient")

    # Create summary request
    request = PatientSummaryRequest(
        audience=audience,
        include_vitals=include_vitals,
        include_medications=include_medications,
        include_diagnoses=include_diagnoses,
        max_length=max_length
    )
    logger.debug("Summary request created", request_params=request.model_dump())

    # Generate summary
    start_time = time.time()
    summary = ai_service.generate_patient_summary(patient, notes, request)
    ai_summary_duration.labels(audience=audience).observe(time.time() - start_time)

    logger.info("Patient summary generated successfully", patient_id=str(patient_id))

    return PatientSummaryResponse(**summary)


@router.post("/patients/{patient_id}/summary", response_model=PatientSummaryResponse)
async def generate_custom_patient_summary(
        patient_id: uuid.UUID = Path(..., description="Patient ID"),
        request: PatientSummaryRequest = None,
        db: Session = Depends(get_db)
):
    """Generate a custom patient summary with specific parameters."""

    logger.info("Generating custom patient summary", patient_id=str(patient_id))
    ai_summary_requests.labels(audience=request.audience).inc()

    # Get patient
    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        operation_errors.labels(operation='summary_generate', error_type='patient_not_found').inc()
        raise HTTPException(status_code=404, detail="Patient not found")

    # Get patient notes
    notes = db.query(PatientNote).filter(
        PatientNote.patient_id == patient_id
    ).order_by(PatientNote.encounter_date.desc()).all()

    if not notes:
        operation_errors.labels(operation='summary_generate', error_type='no_notes').inc()
        raise HTTPException(status_code=400, detail="No notes found for this patient")

    # Generate summary
    start_time = time.time()
    summary = ai_service.generate_patient_summary(patient, notes, request)
    ai_summary_duration.labels(audience=request.audience).observe(time.time() - start_time)

    logger.info("Custom patient summary generated successfully", patient_id=str(patient_id))

    return PatientSummaryResponse(**summary)

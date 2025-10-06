"""API route handlers for patient notes."""

import time
import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy.orm import Session

from app.database import get_db
from app.logging_config import get_logger
from app.models import Patient, PatientNote
from app.schemas import PatientNoteCreate, PatientNoteResponse
from app.services.ai_service import ai_service
from app.metrics import note_operations, db_query_duration, total_notes, operation_errors

logger = get_logger(__name__)
router = APIRouter(prefix="/api/v1", tags=["Patient Notes"])


@router.post("/patients/{patient_id}/notes", response_model=PatientNoteResponse)
async def create_patient_note(
        patient_id: uuid.UUID = Path(..., description="Patient ID"),
        note_data: PatientNoteCreate = None,
        db: Session = Depends(get_db)
):
    """Create a new patient note."""

    logger.info("Creating patient note", patient_id=str(patient_id))
    note_operations.labels(operation='create').inc()

    # Verify patient exists
    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        operation_errors.labels(operation='note_create', error_type='patient_not_found').inc()
        raise HTTPException(status_code=404, detail="Patient not found")

    # Extract SOAP data from content
    soap_data = ai_service.extract_soap_data(note_data.content)
    vital_signs = ai_service.extract_vital_signs(note_data.content)
    logger.debug("Extracted SOAP and vitals", soap_sections=list(soap_data.keys()), vital_count=len(vital_signs))

    # Create note
    note = PatientNote(
        patient_id=patient_id,
        **note_data.model_dump()
    )
    note.soap_data = soap_data
    note.vital_signs = vital_signs
    logger.debug("Created note with SOAP data", note_type=note_data.note_type, has_soap=bool(soap_data))

    db.add(note)
    db.commit()
    db.refresh(note)

    # Update total notes gauge
    note_count = db.query(PatientNote).count()
    total_notes.set(note_count)

    logger.info("Patient note created successfully", note_id=str(note.id))

    return PatientNoteResponse.model_validate(note)


@router.get("/patients/{patient_id}/notes", response_model=List[PatientNoteResponse])
async def list_patient_notes(
        patient_id: uuid.UUID = Path(..., description="Patient ID"),
        db: Session = Depends(get_db)
):
    """List all notes for a specific patient."""

    logger.info("Listing patient notes", patient_id=str(patient_id))
    note_operations.labels(operation='list').inc()

    # Verify patient exists
    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    if not patient:
        operation_errors.labels(operation='note_list', error_type='patient_not_found').inc()
        raise HTTPException(status_code=404, detail="Patient not found")

    start_time = time.time()
    notes = db.query(PatientNote).filter(
        PatientNote.patient_id == patient_id
    ).order_by(PatientNote.encounter_date.desc()).all()
    db_query_duration.labels(query_type='note_list').observe(time.time() - start_time)

    return [PatientNoteResponse.model_validate(note) for note in notes]


@router.get("/patients/{patient_id}/notes/{note_id}", response_model=PatientNoteResponse)
async def get_patient_note(
        patient_id: uuid.UUID = Path(..., description="Patient ID"),
        note_id: uuid.UUID = Path(..., description="Note ID"),
        db: Session = Depends(get_db)
):
    """Get a specific patient note."""

    logger.info("Getting patient note", patient_id=str(patient_id), note_id=str(note_id))
    note_operations.labels(operation='read').inc()

    start_time = time.time()
    note = db.query(PatientNote).filter(
        PatientNote.id == note_id,
        PatientNote.patient_id == patient_id
    ).first()
    db_query_duration.labels(query_type='note_get').observe(time.time() - start_time)

    if not note:
        operation_errors.labels(operation='note_get', error_type='not_found').inc()
        raise HTTPException(status_code=404, detail="Note not found")

    return PatientNoteResponse.model_validate(note)


@router.delete("/patients/{patient_id}/notes/{note_id}")
async def delete_patient_note(
        patient_id: uuid.UUID = Path(..., description="Patient ID"),
        note_id: uuid.UUID = Path(..., description="Note ID"),
        db: Session = Depends(get_db)
):
    """Delete a patient note."""

    logger.info("Deleting patient note", patient_id=str(patient_id), note_id=str(note_id))
    note_operations.labels(operation='delete').inc()

    note = db.query(PatientNote).filter(
        PatientNote.id == note_id,
        PatientNote.patient_id == patient_id
    ).first()
    if not note:
        operation_errors.labels(operation='note_delete', error_type='not_found').inc()
        raise HTTPException(status_code=404, detail="Note not found")

    db.delete(note)
    db.commit()

    # Update total notes gauge
    note_count = db.query(PatientNote).count()
    total_notes.set(note_count)

    logger.info("Patient note deleted successfully", note_id=str(note_id))

    return {"message": "Note deleted successfully"}

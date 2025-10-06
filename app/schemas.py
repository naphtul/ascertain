"""Pydantic schemas for request/response validation."""

import uuid
from datetime import datetime, date
from typing import List, Optional, Dict, Any

from pydantic import BaseModel, Field


class PatientBase(BaseModel):
    """Base patient schema."""
    medical_record_number: str = Field(..., min_length=1, max_length=50)
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    date_of_birth: date
    gender: Optional[str] = Field(None, max_length=20)
    height_cm: Optional[int] = Field(None, ge=30, le=300)
    weight_kg: Optional[float] = Field(None, ge=0.5, le=500)
    blood_type: Optional[str] = Field(None, max_length=5)
    emergency_contact_name: Optional[str] = Field(None, max_length=200)
    emergency_contact_phone: Optional[str] = Field(None, max_length=20)
    emergency_contact_relationship: Optional[str] = Field(None, max_length=50)
    allergies: Optional[List[str]] = None
    chronic_conditions: Optional[List[str]] = None
    current_medications: Optional[Dict[str, Any]] = None
    insurance_provider: Optional[str] = Field(None, max_length=100)
    insurance_policy_number: Optional[str] = Field(None, max_length=50)


class PatientCreate(PatientBase):
    """Schema for creating a new patient."""
    pass


class PatientUpdate(BaseModel):
    """Schema for updating a patient."""
    first_name: Optional[str] = Field(None, min_length=1, max_length=100)
    last_name: Optional[str] = Field(None, min_length=1, max_length=100)
    date_of_birth: Optional[date] = None
    gender: Optional[str] = Field(None, max_length=20)
    height_cm: Optional[int] = Field(None, ge=30, le=300)
    weight_kg: Optional[float] = Field(None, ge=0.5, le=500)
    blood_type: Optional[str] = Field(None, max_length=5)
    emergency_contact_name: Optional[str] = Field(None, max_length=200)
    emergency_contact_phone: Optional[str] = Field(None, max_length=20)
    emergency_contact_relationship: Optional[str] = Field(None, max_length=50)
    allergies: Optional[List[str]] = None
    chronic_conditions: Optional[List[str]] = None
    current_medications: Optional[Dict[str, Any]] = None
    insurance_provider: Optional[str] = Field(None, max_length=100)
    insurance_policy_number: Optional[str] = Field(None, max_length=50)


class PatientResponse(PatientBase):
    """Schema for patient response."""
    id: uuid.UUID
    age: int
    bmi: Optional[float]
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PatientNoteBase(BaseModel):
    """Base patient note schema."""
    note_type: str = Field(..., max_length=50)
    content: str = Field(..., min_length=1)
    encounter_date: datetime
    signed_by: str = Field(..., min_length=1, max_length=200)
    signed_by_credentials: Optional[str] = Field(None, max_length=100)
    department: Optional[str] = Field(None, max_length=100)
    chief_complaint: Optional[str] = None
    vital_signs: Optional[Dict[str, Any]] = None
    diagnoses: Optional[List[str]] = None
    medications_prescribed: Optional[Dict[str, Any]] = None
    follow_up_instructions: Optional[str] = None


class PatientNoteCreate(PatientNoteBase):
    """Schema for creating a new patient note."""
    pass


class PatientNoteResponse(PatientNoteBase):
    """Schema for patient note response."""
    id: uuid.UUID
    patient_id: uuid.UUID
    soap_data: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PaginationParams(BaseModel):
    """Schema for pagination parameters."""
    cursor: Optional[str] = None
    limit: int = Field(20, ge=1, le=100)
    sort: Optional[str] = Field(None, pattern=r"^[a-zA-Z_]+:(asc|desc)$")


class PaginatedResponse(BaseModel):
    """Schema for paginated responses."""
    data: List[Any]
    pagination: Dict[str, Any]


class PatientSummaryRequest(BaseModel):
    """Schema for custom patient summary requests."""
    audience: str = Field("clinical", pattern=r"^(clinical|family|insurance|emergency|specialist)$")
    include_vitals: bool = True
    include_medications: bool = True
    include_diagnoses: bool = True
    max_length: Optional[int] = Field(None, ge=100, le=2000)


class PatientSummaryResponse(BaseModel):
    """Schema for patient summary response."""
    patient_id: uuid.UUID
    patient_heading: str
    summary_text: str
    audience: str
    generated_at: datetime
    note_count: int

"""SQLAlchemy models for the healthcare API."""

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Column, String, DateTime, Date, Integer, Numeric, Text, ForeignKey, JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base


class Patient(Base):
    """Patient model with comprehensive health information."""

    __tablename__ = "patients"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    medical_record_number = Column(String(50), unique=True, nullable=False, index=True)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    date_of_birth = Column(Date, nullable=False)
    gender = Column(String(20))  # M, F, Other, Prefer not to say
    height_cm = Column(Integer)  # Height in centimeters
    weight_kg = Column(Numeric(5, 2))  # Weight in kilograms
    blood_type = Column(String(5))  # A+, B-, O+, etc.
    emergency_contact_name = Column(String(200))
    emergency_contact_phone = Column(String(20))
    emergency_contact_relationship = Column(String(50))
    allergies = Column(JSON)  # JSON array for SQLite compatibility
    chronic_conditions = Column(JSON)  # JSON array for SQLite compatibility
    current_medications = Column(JSON)  # Structured medication data
    insurance_provider = Column(String(100))
    insurance_policy_number = Column(String(50))
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    # Relationship to notes
    notes = relationship("PatientNote", back_populates="patient", cascade="all, delete-orphan")

    @property
    def age(self) -> int:
        """Calculate patient age."""
        today = datetime.now().date()
        return today.year - self.date_of_birth.year - (
            (today.month, today.day) < (self.date_of_birth.month, self.date_of_birth.day)
        )

    @property
    def bmi(self) -> Optional[float]:
        """Calculate BMI if height and weight are available."""
        if self.height_cm and self.weight_kg:
            height_m = self.height_cm / 100
            return float(self.weight_kg) / (height_m ** 2)
        return None


class PatientNote(Base):
    """Patient note model with comprehensive metadata."""

    __tablename__ = "patient_notes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_id = Column(UUID(as_uuid=True), ForeignKey("patients.id", ondelete="CASCADE"), nullable=False)
    note_type = Column(String(50), nullable=False)  # admission, follow_up, discharge, emergency, routine
    content = Column(Text, nullable=False)
    soap_data = Column(JSON)  # Structured SOAP data extraction
    encounter_date = Column(DateTime, nullable=False)
    signed_by = Column(String(200), nullable=False)  # Doctor/nurse name
    signed_by_credentials = Column(String(100))  # MD, RN, NP, etc.
    department = Column(String(100))  # Cardiology, Emergency, etc.
    chief_complaint = Column(Text)
    vital_signs = Column(JSON)  # Structured vital signs data
    diagnoses = Column(JSON)  # JSON array for SQLite compatibility
    medications_prescribed = Column(JSON)  # Structured medication data
    follow_up_instructions = Column(Text)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc),
                        onupdate=lambda: datetime.now(timezone.utc))

    # Relationship to patient
    patient = relationship("Patient", back_populates="notes")

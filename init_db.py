#!/usr/bin/env python3
"""Database initialization script with sample data."""

from datetime import datetime, date

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.database import Base
from app.models import Patient, PatientNote

# Create database engine
engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_database():
    """Initialize database with tables and sample data."""

    # Create all tables
    Base.metadata.create_all(bind=engine)
    print("Database tables created successfully")

    # Create session
    db = SessionLocal()

    try:
        # Check if data already exists
        existing_patients = db.query(Patient).count()
        if existing_patients > 0:
            print(f"Database already contains {existing_patients} patients. Skipping sample data creation.")
            return

        # Create sample patients
        sample_patients = [
            Patient(
                medical_record_number="MRN001",
                first_name="John",
                last_name="Doe",
                date_of_birth=date(1985, 3, 15),
                gender="M",
                height_cm=175,
                weight_kg=80.5,
                blood_type="A+",
                emergency_contact_name="Jane Doe",
                emergency_contact_phone="555-0123",
                emergency_contact_relationship="Spouse",
                allergies=["Penicillin", "Shellfish"],
                chronic_conditions=["Hypertension", "Type 2 Diabetes"],
                current_medications={
                    "metformin": {"dose": "500mg", "frequency": "twice daily"},
                    "lisinopril": {"dose": "10mg", "frequency": "once daily"}
                },
                insurance_provider="Blue Cross Blue Shield",
                insurance_policy_number="BC123456789"
            ),
            Patient(
                medical_record_number="MRN002",
                first_name="Sarah",
                last_name="Smith",
                date_of_birth=date(1992, 7, 22),
                gender="F",
                height_cm=165,
                weight_kg=62.0,
                blood_type="O-",
                emergency_contact_name="Mike Smith",
                emergency_contact_phone="555-0456",
                emergency_contact_relationship="Brother",
                allergies=["Latex"],
                chronic_conditions=["Asthma"],
                current_medications={
                    "albuterol": {"dose": "90mcg", "frequency": "as needed"},
                    "fluticasone": {"dose": "220mcg", "frequency": "twice daily"}
                },
                insurance_provider="Aetna",
                insurance_policy_number="AET987654321"
            ),
            Patient(
                medical_record_number="MRN003",
                first_name="Robert",
                last_name="Johnson",
                date_of_birth=date(1978, 11, 8),
                gender="M",
                height_cm=180,
                weight_kg=95.0,
                blood_type="B+",
                emergency_contact_name="Mary Johnson",
                emergency_contact_phone="555-0789",
                emergency_contact_relationship="Wife",
                allergies=[],
                chronic_conditions=["High Cholesterol"],
                current_medications={
                    "atorvastatin": {"dose": "20mg", "frequency": "once daily"}
                },
                insurance_provider="Cigna",
                insurance_policy_number="CIG456789123"
            )
        ]

        # Add patients to database
        for patient in sample_patients:
            db.add(patient)

        db.commit()
        print(f"Created {len(sample_patients)} sample patients")

        # Create sample notes for the first patient
        john_doe = db.query(Patient).filter(Patient.medical_record_number == "MRN001").first()

        sample_notes = [
            PatientNote(
                patient_id=john_doe.id,
                note_type="admission",
                content="""SOAP Note - Encounter Date: 2023-10-26
Patient: MRN001

S: Pt presents today for annual physical check-up. No chief complaints.
   Reports generally good health, denies chest pain, SOB, HA, dizziness.
   Family hx of elevated cholesterol (dad), no significant personal PMH
   issues reported. States routine exercise (~2x/wk), balanced diet but
   with occasional fast-food. Denies tobacco use, reports occasional
   ETOH socially.

O:
Vitals:
BP: 128/82 mmHg
HR: 72 bpm, regular
RR: 16 breaths/min
Temp: 98.2°F oral
Ht: 5'10", Wt: 192 lbs, BMI: 27.5 (overweight)
General appearance: Alert, NAD, pleasant and cooperative.
Skin: Clear, normal moisture/turgor
HEENT: PERRLA, EOMI, no scleral icterus. Oral mucosa moist, throat clear, no erythema
CV: Regular rate & rhythm, no murmurs, rubs or gallops
Lungs: CTA bilaterally, no wheezing or crackles
ABD: Soft, NT/ND, bowel sounds normal
Neuro: CN II-XII intact, normal strength & sensation bilat
EXT: No edema, pulses +2 bilaterally
Labs ordered: CBC, CMP, Lipid panel

A:
Adult annual health exam, generally healthy
Possible overweight (BMI 27.5), recommend lifestyle modifications
Family hx of hyperlipidemia, screening initiated

P:
Advised pt on healthier diet, increasing weekly exercise frequency to at least 3-4 times/week
Scheduled follow-up visit to review lab results and cholesterol levels in approx. 5 months
Routine annual influenza vaccine administered today - tolerated well
No Rx prescribed at this visit.

Signed:
Dr. Mark Reynolds, MD
Internal Medicine""",
                encounter_date=datetime(2023, 10, 26, 10, 0),
                signed_by="Dr. Mark Reynolds",
                signed_by_credentials="MD",
                department="Internal Medicine",
                chief_complaint="Annual physical examination",
                vital_signs={
                    "blood_pressure": "128/82",
                    "heart_rate": 72,
                    "temperature": 98.2,
                    "weight": 192
                },
                diagnoses=["Overweight", "Family history of hyperlipidemia"],
                medications_prescribed={},
                follow_up_instructions="Follow-up in 5 months for lab review"
            ),
            PatientNote(
                patient_id=john_doe.id,
                note_type="follow_up",
                content="""SOAP Note - Encounter Date: 2024-03-15 (Follow-Up Visit)
Patient: MRN001

S: Pt returns for follow-up on cholesterol, as planned in prior physical.
   Labs drawn on previous encounter showing:
   - Elevated LDL (165 mg/dL)
   - Mildly reduced HDL (38 mg/dL)
   - Triglycerides at upper normal limits (145 mg/dL)

   Pt admits difficulty adhering strictly to suggested dietary changes, but did
   slightly increase physical activity. Denies chest discomfort, palpitations,
   SOB, orthopnea, or PND.

O:
Vitals today:
BP: 134/84 mmHg
HR: 78 bpm
Weight stable at 192 lbs
Physical Exam unchanged from last assessment, no new findings.

Review of labs (drawn on 2023-10-26):
LDL cholesterol elevated at 165 mg/dL (desirable <100 mg/dL)
HDL low at 38 mg/dL (desired >40 mg/dL)
Triglycerides borderline at 145 mg/dL (normal <150 mg/dL)
No indications of DM, liver or kidney dysfunction observed on CMP results.

A:
Hyperlipidemia
Overweight status, decreased HDL
Stable vitals, no acute distress or cardiovascular symptoms

P:
Initiate atorvastatin 20 mg PO daily qHS; discussed risks/benefits with pt
Pt advised again regarding diet and lifestyle modifications
Recommend continued aerobic exercise (at least 4 sessions/week, moderate intensity, 30-40 mins per session)
Repeat lipid panel, LFTs after 3 months of statin therapy initiation
Return for follow-up in 3 months or earlier if any adverse reaction occurs.

Prescription Note:
Atorvastatin 20mg tab Disp: #90 (ninety) tabs Sig: 1 tablet PO daily at bedtime Refills: 3

Signed:
Dr. Mark Reynolds, MD
Internal Medicine""",
                encounter_date=datetime(2024, 3, 15, 14, 30),
                signed_by="Dr. Mark Reynolds",
                signed_by_credentials="MD",
                department="Internal Medicine",
                chief_complaint="Follow-up for elevated cholesterol",
                vital_signs={
                    "blood_pressure": "134/84",
                    "heart_rate": 78,
                    "weight": 192
                },
                diagnoses=["Hyperlipidemia", "Overweight"],
                medications_prescribed={
                    "atorvastatin": {"dose": "20mg", "frequency": "once daily at bedtime", "refills": 3}
                },
                follow_up_instructions="Return in 3 months for lipid panel and LFTs"
            )
        ]

        # Add notes to database
        for note in sample_notes:
            db.add(note)

        db.commit()
        print(f"Created {len(sample_notes)} sample notes")

        print("Database initialization completed successfully!")

    except Exception as e:
        db.rollback()
        print(f"Error initializing database: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    init_database()

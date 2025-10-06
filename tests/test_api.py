"""Basic tests for the Healthcare API."""

import uuid

import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import get_db, Base
from app.main import app

# Test database
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# Create tables once at module level
@pytest.fixture(scope="module", autouse=True)
def setup_database():
    """Set up a test database."""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


# Create a new database session for each test
def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def db():
    """Create a fresh database session with a rollback at the end of the test."""
    connection = engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def client(db):
    """Create a test client with a clean database for each test."""
    # Type annotation to help the IDE understand this is a FastAPI app
    fastapi_app: FastAPI = app

    def _get_db_override():
        try:
            yield db
        finally:
            pass

    fastapi_app.dependency_overrides[get_db] = _get_db_override
    with TestClient(fastapi_app) as test_client:
        yield test_client
    fastapi_app.dependency_overrides.clear()


@pytest.fixture
def sample_patient():
    """Create a sample patient for testing."""
    return {
        "medical_record_number": "TEST001",
        "first_name": "Test",
        "last_name": "Patient",
        "date_of_birth": "1990-01-01",
        "gender": "M",
        "height_cm": 175,
        "weight_kg": 70.0,
        "blood_type": "A+",
        "emergency_contact_name": "Emergency Contact",
        "emergency_contact_phone": "555-0123",
        "emergency_contact_relationship": "Spouse"
    }


def test_health_check(client):
    """Test health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_create_patient(client, sample_patient):
    """Test patient creation."""
    response = client.post("/api/v1/patients", json=sample_patient)
    assert response.status_code == 200
    data = response.json()
    assert data["first_name"] == "Test"
    assert data["last_name"] == "Patient"
    assert data["medical_record_number"] == "TEST001"
    assert "id" in data


def test_get_patient(client, sample_patient):
    """Test getting a specific patient."""
    # Create a patient first
    create_response = client.post("/api/v1/patients", json=sample_patient)
    patient_id = create_response.json()["id"]

    # Get patient
    response = client.get(f"/api/v1/patients/{patient_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["first_name"] == "Test"


def test_list_patients(client, sample_patient):
    """Test listing patients."""
    # Create a patient first
    client.post("/api/v1/patients", json=sample_patient)

    # List patients
    response = client.get("/api/v1/patients")
    assert response.status_code == 200
    data = response.json()
    assert "data" in data
    assert "pagination" in data
    assert len(data["data"]) >= 1


def test_create_patient_note(client, sample_patient):
    """Test creating a patient note."""
    # Create a patient first
    create_response = client.post("/api/v1/patients", json=sample_patient)
    patient_id = create_response.json()["id"]

    # Create note
    note_data = {
        "note_type": "admission",
        "content": "Patient presents with chest pain. S: Reports chest discomfort. O: BP 140/90, HR 85. A: Possible angina. P: Order EKG, start monitoring.",
        "encounter_date": "2024-01-15T10:00:00",
        "signed_by": "Dr. Test",
        "signed_by_credentials": "MD",
        "department": "Emergency",
        "chief_complaint": "Chest pain"
    }

    response = client.post(f"/api/v1/patients/{patient_id}/notes", json=note_data)
    assert response.status_code == 200
    data = response.json()
    assert data["note_type"] == "admission"
    assert data["signed_by"] == "Dr. Test"


def test_get_patient_notes(client, sample_patient):
    """Test getting patient notes."""
    # Create patient and note
    create_response = client.post("/api/v1/patients", json=sample_patient)
    patient_id = create_response.json()["id"]

    note_data = {
        "note_type": "admission",
        "content": "Test note content",
        "encounter_date": "2024-01-15T10:00:00",
        "signed_by": "Dr. Test"
    }
    client.post(f"/api/v1/patients/{patient_id}/notes", json=note_data)

    # Get notes
    response = client.get(f"/api/v1/patients/{patient_id}/notes")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1


def test_patient_summary(client, sample_patient):
    """Test patient summary generation."""
    # Create patient and note
    create_response = client.post("/api/v1/patients", json=sample_patient)
    patient_id = create_response.json()["id"]

    note_data = {
        "note_type": "admission",
        "content": "Patient presents with chest pain. S: Reports chest discomfort. O: BP 140/90, HR 85. A: Possible angina. P: Order EKG, start monitoring.",
        "encounter_date": "2024-01-15T10:00:00",
        "signed_by": "Dr. Test"
    }
    client.post(f"/api/v1/patients/{patient_id}/notes", json=note_data)

    # Generate summary
    response = client.get(f"/api/v1/patients/{patient_id}/summary")
    assert response.status_code == 200
    data = response.json()
    assert "patient_heading" in data
    assert "summary_text" in data
    assert data["audience"] == "clinical"


def test_patient_not_found(client):
    """Test getting non-existent patient."""
    fake_id = str(uuid.uuid4())
    response = client.get(f"/api/v1/patients/{fake_id}")
    assert response.status_code == 404


def test_duplicate_mrn(client, sample_patient):
    """Test creating patient with duplicate MRN."""
    # Create first patient
    client.post("/api/v1/patients", json=sample_patient)

    # Try to create second patient with same MRN
    response = client.post("/api/v1/patients", json=sample_patient)
    assert response.status_code == 400

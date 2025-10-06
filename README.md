# Healthcare Data Processing API

A robust FastAPI-based backend application for managing patient medical records and generating AI-powered summaries using HuggingFace models.

## Features

- **Patient Management**: Complete CRUD operations for patient records with comprehensive health information
- **Medical Notes**: SOAP note management with structured data extraction
- **AI-Powered Summaries**: Generate patient summaries tailored to different audiences (clinical, family, insurance, emergency, specialist)
- **Cursor-Based Pagination**: Efficient pagination with sorting and filtering
- **Structured Logging**: Comprehensive observability with correlation IDs
- **Kubernetes Ready**: Full Kubernetes deployment with minikube support
- **Monitoring**: Prometheus metrics and Grafana dashboards for observability
- **OpenAPI Documentation**: Auto-generated API documentation with Swagger UI

## Architecture

- **Backend**: FastAPI with async support
- **Database**: PostgreSQL with SQLAlchemy ORM
- **AI**: HuggingFace Transformers for local model inference
- **Deployment**: Kubernetes with minikube
- **Logging**: Structured logging with JSON format
- **Monitoring**: Prometheus metrics, Grafana dashboards, health checks and readiness probes

## Quick Start

### Prerequisites

- Python 3.13+
- Poetry (for dependency management)
- Docker
- minikube
- kubectl

### Local Development

#### Option 1: Docker Compose (Recommended)

1. **Clone and setup**:
   ```bash
   git clone <repository-url>
   cd Ascertain
   ```

2. **Configure environment**:
   ```bash
   cp .env.example .env
   # Edit .env to customize settings (optional)
   ```

3. **Start the application**:
   ```bash
   docker-compose up --build
   ```

   This will:
   - Start PostgreSQL with health checks
   - Build and start the FastAPI application
   - Automatically initialize the database with sample data
   - Wait for services to be healthy before starting

4. **Access the API**:
   - API: http://localhost:8000
   - Swagger UI: http://localhost:8000/docs
   - Health Check: http://localhost:8000/health
   - Prometheus: http://localhost:9090
   - Grafana: http://localhost:3000 (username: admin, password: from .env)

5. **Stop the application**:
   ```bash
   docker-compose down
   ```

#### Option 2: Manual Setup

1. **Clone and setup**:
   ```bash
   git clone <repository-url>
   cd Ascertain
   poetry install
   ```

2. **Configure environment**:
   ```bash
   cp .env.example .env
   # Edit .env to customize settings (optional)
   ```

3. **Start PostgreSQL**:
   ```bash
   # Load credentials from .env
   source .env

   docker run --name postgres-healthcare \
     -e POSTGRES_DB=ascertain \
     -e POSTGRES_USER=${DATABASE_USER} \
     -e POSTGRES_PASSWORD=${DATABASE_PASSWORD} \
     -p 5432:5432 \
     -d postgres:15-alpine
   ```

4. **Initialize database**:
   ```bash
   poetry run python init_db.py
   ```

5. **Run the application**:
   ```bash
   poetry run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

6. **Access the API**:
   - API: http://localhost:8000
   - Swagger UI: http://localhost:8000/docs
   - Health Check: http://localhost:8000/health

### Kubernetes Deployment

1. **Start minikube**:
   ```bash
   minikube start
   minikube addons enable ingress
   ```

2. **Build and load Docker image**:
   ```bash
   docker build -t healthcare-api:latest .
   minikube image load healthcare-api:latest
   ```

   **Note**: You need to rebuild and reload the image after any code changes:
   ```bash
   docker build -t healthcare-api:latest . && minikube image load healthcare-api:latest
   ```

3. **Create Kubernetes secrets**:

   **IMPORTANT**: Do not use the `k8s/secret.yaml` file directly as it contains only placeholders. Instead, create secrets from your `.env` file:

   ```bash
   # Load credentials from .env
   source .env

   # Create the namespace first
   kubectl apply -f k8s/namespace.yaml

   # Create secrets from environment variables
   kubectl create secret generic healthcare-api-secrets \
     --from-literal=DATABASE_USER=${DATABASE_USER} \
     --from-literal=DATABASE_PASSWORD=${DATABASE_PASSWORD} \
     --from-literal=HF_API_TOKEN=${HF_API_TOKEN} \
     -n healthcare-api
   ```

   Alternatively, if you prefer to use the YAML file with base64-encoded values:
   ```bash
   # Encode your credentials (replace with your actual values)
   echo -n "your_db_user" | base64
   echo -n "your_db_password" | base64
   echo -n "your_hf_token" | base64

   # Edit k8s/secret.yaml and replace the empty values with the base64 output
   # Then apply:
   kubectl apply -f k8s/secret.yaml
   ```

4. **Deploy to Kubernetes**:
   ```bash
   kubectl apply -f k8s/configmap.yaml
   kubectl apply -f k8s/postgres/
   kubectl apply -f k8s/api/
   kubectl apply -f k8s/monitoring/
   ```

5. **Wait for PostgreSQL to be ready**:
   ```bash
   kubectl wait --for=condition=ready pod -l app=postgres -n healthcare-api --timeout=60s
   ```

6. **Initialize database with sample data**:
   ```bash
   kubectl apply -f k8s/init-db-job.yaml
   kubectl wait --for=condition=complete job/init-db -n healthcare-api --timeout=60s
   kubectl logs job/init-db -n healthcare-api
   ```

7. **Access the application**:
   ```bash
   # Access the API
   minikube service healthcare-api-service -n healthcare-api

   # Access Grafana
   minikube service grafana-service -n healthcare-api

   # Access Prometheus
   kubectl port-forward -n healthcare-api svc/prometheus-service 9090:9090
   ```

## API Endpoints

### System
- `GET /health` - Health check endpoint
- `GET /metrics` - Prometheus metrics endpoint

### Patients
- `GET /api/v1/patients` - List patients (with pagination, sorting, filtering)
- `GET /api/v1/patients/{id}` - Get specific patient
- `POST /api/v1/patients` - Create new patient
- `PUT /api/v1/patients/{id}` - Update patient
- `DELETE /api/v1/patients/{id}` - Delete patient

### Patient Notes
- `POST /api/v1/patients/{id}/notes` - Create patient note
- `GET /api/v1/patients/{id}/notes` - List patient notes
- `GET /api/v1/patients/{id}/notes/{note_id}` - Get specific note
- `DELETE /api/v1/patients/{id}/notes/{note_id}` - Delete note

### AI Summary
- `GET /api/v1/patients/{id}/summary` - Generate patient summary
- `POST /api/v1/patients/{id}/summary` - Generate custom summary

## Database Schema

### Patients Table
- `id` (UUID, Primary Key)
- `medical_record_number` (String, Unique)
- `first_name`, `last_name` (String)
- `date_of_birth` (Date)
- `gender`, `height_cm`, `weight_kg`, `blood_type`
- `emergency_contact_*` fields
- `allergies`, `chronic_conditions` (Arrays)
- `current_medications` (JSON)
- `insurance_*` fields
- `created_at`, `updated_at` (Timestamps)

### Patient Notes Table
- `id` (UUID, Primary Key)
- `patient_id` (UUID, Foreign Key)
- `note_type` (String: admission, follow_up, discharge, emergency, routine)
- `content` (Text)
- `soap_data` (JSON: structured SOAP extraction)
- `encounter_date` (DateTime)
- `signed_by`, `signed_by_credentials`, `department`
- `chief_complaint`, `vital_signs`, `diagnoses`, `medications_prescribed`
- `follow_up_instructions`
- `created_at`, `updated_at` (Timestamps)

## AI Summary Generation

The API generates patient summaries using HuggingFace models, tailored to different audiences:

### Audience Types
- **Clinical**: Medical terminology, diagnoses, treatments
- **Family**: Plain language, patient comfort focus
- **Insurance**: Procedures, billing codes, resource utilization
- **Emergency**: Critical information, allergies, medications
- **Specialist**: Relevant history, previous consultations

### Example Usage
```bash
# Generate clinical summary
curl "http://localhost:8000/api/v1/patients/{patient_id}/summary?audience=clinical"

# Generate family-friendly summary
curl "http://localhost:8000/api/v1/patients/{patient_id}/summary?audience=family"
```

## Pagination

The API uses cursor-based pagination for efficient data retrieval:

```bash
# First page
curl "http://localhost:8000/api/v1/patients?limit=20&sort=last_name:asc"

# Next page using cursor
curl "http://localhost:8000/api/v1/patients?cursor=eyJpZCI6IjEyMyJ9&limit=20"
```

## Configuration

Environment variables can be configured in the `.env` file. Copy `.env.example` to `.env` and customize as needed:

```bash
cp .env.example .env
```

### Available Configuration Options

#### Database Configuration
```env
# PostgreSQL credentials
DATABASE_USER=your_database_user
DATABASE_PASSWORD=your_database_password

# PostgreSQL connection string
DATABASE_URL=postgresql://your_database_user:your_database_password@localhost:5432/ascertain

# Enable SQL query logging for debugging
DATABASE_ECHO=false
```

#### AI Model Configuration
```env
# HuggingFace API token (optional, for private models)
HF_API_TOKEN=

# Model to use for AI-powered summaries
HF_MODEL_NAME=google/flan-t5-base

# Disable AI model loading completely (uses rule-based summaries only)
DISABLE_AI_MODEL=false

# Use AI summaries (true) or rule-based summaries (false)
USE_AI_SUMMARY=true
```

#### Logging Configuration
```env
# Log level: DEBUG, INFO, WARNING, ERROR, CRITICAL
LOG_LEVEL=INFO

# Log format: json or console
LOG_FORMAT=json
```

#### Monitoring Configuration
```env
# Grafana admin password
GRAFANA_PASSWORD=admin
```

### Docker Compose Configuration

The `docker-compose.yml` includes:
- PostgreSQL 15 with health checks
- FastAPI application with hot reload
- Prometheus for metrics collection
- Grafana for monitoring dashboards
- Automatic database initialization
- Service health monitoring
- Volume mounting for development
- Proper service dependencies

## Testing

Run the test suite:
```bash
poetry run pytest tests/ -v
```

## Monitoring and Observability

### Prometheus Metrics

The application exposes Prometheus metrics at `/metrics` endpoint, including:
- **HTTP Request Metrics**: Request rate, response time, status codes
- **Application Metrics**: Active requests, request duration histograms
- **System Metrics**: Memory usage, CPU usage

### Grafana Dashboards

Pre-configured dashboards for monitoring:
- **Healthcare API Metrics**: Request rate, response time (p95), error rate, active requests
- Custom dashboards can be created using the Grafana UI

#### Accessing Grafana

**Docker Compose:**
- URL: http://localhost:3000
- Username: `admin`
- Password: Set in `.env` (GRAFANA_PASSWORD)

**Kubernetes:**
```bash
# Access Grafana
minikube service grafana-service -n healthcare-api

# Or use port forwarding
kubectl port-forward -n healthcare-api svc/grafana-service 3000:3000
```

#### Grafana Initial Setup

1. Log in with admin credentials
2. Navigate to Dashboards
3. The "Healthcare API Metrics" dashboard is pre-configured
4. Create custom dashboards as needed
![Graphana.png](examples/Graphana.png)

### Prometheus

**Docker Compose:**
- URL: http://localhost:9090
- No authentication required

**Kubernetes:**
```bash
# Port forward to access Prometheus UI
kubectl port-forward -n healthcare-api svc/prometheus-service 9090:9090
```

### Structured Logging

- **Health Checks**: `/health` endpoint for liveness/readiness probes
- **Structured Logging**: JSON format with correlation IDs
- **Metrics**: Request timing, database query performance
- **Error Tracking**: Comprehensive error logging with context

## Development

### Project Structure
```
app/
├── main.py              # FastAPI application
├── models.py            # SQLAlchemy models
├── schemas.py           # Pydantic schemas
├── config.py            # Configuration settings
├── database.py          # Database connection
├── logging_config.py    # Logging configuration
└── services/
    └── ai_service.py    # AI summary generation

k8s/                     # Kubernetes manifests
├── namespace.yaml
├── configmap.yaml
├── secret.yaml
├── postgres/            # PostgreSQL deployment
├── api/                 # API deployment
└── monitoring/          # Prometheus and Grafana

tests/                   # Test files
```

### Adding New Features

1. **Models**: Add to `app/models.py`
2. **Schemas**: Add to `app/schemas.py`
3. **Endpoints**: Add to `app/main.py`
4. **Services**: Add to `app/services/`
5. **Tests**: Add to `tests/`

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## License

This project is licensed under the MIT License.

## Support

For questions or issues, please open a GitHub issue or contact the development team.


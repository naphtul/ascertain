"""Custom Prometheus metrics for healthcare API."""

from prometheus_client import Counter, Histogram, Gauge

# Patient operation metrics
patient_operations = Counter(
    'healthcare_patient_operations_total',
    'Total number of patient operations',
    ['operation']  # create, read, update, delete, list
)

# Note operation metrics
note_operations = Counter(
    'healthcare_note_operations_total',
    'Total number of note operations',
    ['operation']  # create, read, delete, list
)

# AI summary generation metrics
ai_summary_requests = Counter(
    'healthcare_ai_summary_requests_total',
    'Total number of AI summary generation requests',
    ['audience']  # clinical, family, insurance, emergency, specialist
)

ai_summary_duration = Histogram(
    'healthcare_ai_summary_duration_seconds',
    'Duration of AI summary generation',
    ['audience'],
    buckets=(0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0)
)

# Database query metrics
db_query_duration = Histogram(
    'healthcare_db_query_duration_seconds',
    'Duration of database queries',
    ['query_type'],  # patient_list, patient_get, note_list, note_get
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0)
)

# Active patients and notes metrics
active_patients = Gauge(
    'healthcare_active_patients_total',
    'Total number of active patients in the system'
)

total_notes = Gauge(
    'healthcare_notes_total',
    'Total number of notes in the system'
)

# Search operation metrics
patient_search_operations = Counter(
    'healthcare_patient_search_total',
    'Total number of patient search operations'
)

# Pagination metrics
pagination_cursor_requests = Counter(
    'healthcare_pagination_cursor_requests_total',
    'Total number of requests using cursor-based pagination'
)

# Error metrics by operation
operation_errors = Counter(
    'healthcare_operation_errors_total',
    'Total number of errors by operation type',
    ['operation', 'error_type']
)

# Summary generation audience distribution
summary_audience_distribution = Counter(
    'healthcare_summary_audience_total',
    'Distribution of summary generation by audience type',
    ['audience']
)

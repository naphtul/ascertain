#!/bin/bash
# Healthcare API Deployment Script

set -e

echo "Healthcare Data Processing API Deployment Script"
echo "=================================================="

# Check if minikube is running
if ! minikube status >/dev/null 2>&1; then
    echo "Minikube is not running. Starting minikube..."
    minikube start
    minikube addons enable ingress
    echo "Minikube started successfully"
else
    echo "Minikube is already running"
fi

# Build Docker image
echo "Building Docker image..."
docker build -t healthcare-api:latest .
echo "Docker image built successfully"

# Load image into minikube
echo "Loading image into minikube..."
minikube image load healthcare-api:latest
echo "Image loaded into minikube"

# Update poetry lock file
echo "Updating poetry lock file..."
poetry lock
echo "Fixing poetry lock file (transformers optax bug)..."
python3 fix_lock.py
echo "Poetry lock file updated and fixed"

# Apply Kubernetes manifests
echo "Deploying to Kubernetes..."

echo "  Creating namespace..."
kubectl apply -f k8s/namespace.yaml

echo "  Creating configmap..."
kubectl apply -f k8s/configmap.yaml

echo "  Creating secrets..."
kubectl apply -f k8s/secret.yaml

echo "  Deploying PostgreSQL..."
kubectl apply -f k8s/postgres/

echo "  Deploying API..."
kubectl apply -f k8s/api/

echo "Waiting for deployments to be ready..."
kubectl wait --for=condition=available --timeout=300s deployment/postgres -n healthcare-api
kubectl wait --for=condition=available --timeout=300s deployment/healthcare-api -n healthcare-api

echo "Initializing database..."
kubectl run init-db --image=healthcare-api:latest --rm -it --restart=Never -n healthcare-api -- python init_db.py

echo "Getting service URL..."
SERVICE_URL=$(minikube service healthcare-api-service -n healthcare-api --url)
echo "Service available at: $SERVICE_URL"

echo ""
echo "Deployment completed successfully!"
echo ""
echo "Quick Start:"
echo "  • API Documentation: $SERVICE_URL/docs"
echo "  • Health Check: $SERVICE_URL/health"
echo "  • OpenAPI Spec: $SERVICE_URL/openapi.json"
echo ""
echo "Useful Commands:"
echo "  • View logs: kubectl logs -f deployment/healthcare-api -n healthcare-api"
echo "  • Scale API: kubectl scale deployment healthcare-api --replicas=3 -n healthcare-api"
echo "  • Port forward: kubectl port-forward service/healthcare-api-service 8000:8000 -n healthcare-api"
echo ""
echo "Test the API:"
echo "  curl $SERVICE_URL/health"
echo ""


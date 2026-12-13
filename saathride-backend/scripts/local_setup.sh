#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

if [ ! -f ".env" ]; then
  cp .env.example .env
  echo "Created .env from .env.example"
fi

python -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements-dev.txt

echo "Starting DynamoDB Local via Docker Compose..."
docker compose up -d dynamodb-local

echo "Waiting for DynamoDB Local to accept connections..."
sleep 3

echo "Seeding synthetic campus data..."
python -m scripts.seed_data

echo "Setup complete. Start the API server with:"
echo "  uvicorn app.main:app --reload --port 8080"

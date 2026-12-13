# SaathRide Backend — AWS CodeQuest Track 3: Shared Ride

> **Same route. Shared journey.**  
> A university-only shared ride coordination backend built on Python 3.13+, FastAPI, Mangum, DynamoDB, Cognito, Amazon Location Service, EventBridge Scheduler, SQS, SES, AppSync, Step Functions, and AWS CDK (TypeScript).

SaathRide is strictly a **ride coordination platform** for verified university students, staff, and faculty. It contains **no online payments, no wallets, no fare splitting, no commercial cab booking, no driver/fleet management, and no continuous GPS tracking**.

## Project Structure

- `app/` — FastAPI + Mangum application, domain models, Pydantic v2 schemas, DynamoDB repositories, services, AWS integrations, and Lambda workers
- `graphql/` — AWS AppSync GraphQL schema and JavaScript resolvers
- `state-machines/` — AWS Step Functions ASL definition for safety report review
- `infrastructure/` — AWS CDK TypeScript stack (`dev` and `prod` configurations)
- `tests/` — Unit & Moto-backed AWS integration tests
- `scripts/` — Synthetic seed data and local setup script
- `docs/` — Architecture, database schema, AWS services, matching algorithm, security, and API documentation

## Local Development (Zero External Dependencies)

Works out of the box with SQLite and built-in JWT auth (`POST /api/v1/auth/register` and `POST /api/v1/auth/login`):

```bash
cd saathride-backend
cp .env.example .env
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8080
```

Swagger UI is available at `http://localhost:8080/docs`. With `AUTO_SEED_DEMO=true`, demo accounts are seeded automatically (password: `SaathRideDemo#2026`, e.g., `student1@campus.ac.in`, `safety.admin@campus.ac.in`).

## Deploying on Render (Free Tier Blueprint)

This repository includes a root [render.yaml](../render.yaml) Blueprint that provisions:
- **Free Python Web Service** (`saathride-api`, Python `3.13.2`)
- **Free PostgreSQL Database** (`saathride-db`, automatically wired to `DATABASE_URL`)
- Built-in JWT auth (`AUTH_MODE=builtin`), deterministic routing (`ROUTING_MODE=deterministic`), and in-process notifications (`INTEGRATIONS_MODE=inprocess`).

In the Render Dashboard: **New + → Blueprint → Connect Repository** and select `render.yaml`.

## Running Automated Tests

```bash
cd saathride-backend
pytest tests -v
```

## AWS CDK Deployment

```bash
cd saathride-backend/infrastructure
npm install
npx cdk bootstrap
npx cdk synth -c env=dev
npx cdk deploy -c env=dev
```

See [docs/aws-services.md](docs/aws-services.md) for manual SES sender verification and Amazon Location Service prerequisites.

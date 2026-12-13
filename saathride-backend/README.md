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

## Local Development (Without AWS Account)

```bash
cd saathride-backend
cp .env.example .env

# Option A: Automated local setup (Linux/macOS with Docker)
./scripts/local_setup.sh

# Option B: Manual setup
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
docker compose up -d dynamodb-local
python -m scripts.seed_data
uvicorn app.main:app --reload --port 8080
```

Swagger UI is available at `http://localhost:8080/docs`.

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

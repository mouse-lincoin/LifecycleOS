# LifecycleOS Monorepo

Agentic Application Lifecycle Platform — MVP implementation monorepo.

## Structure

```text
apps/web-console/              # Next.js console (Sprint 0 skeleton)
services/lifecycle-api/        # FastAPI + SQLAlchemy + Alembic
services/tool-gateway/         # Tool policy loader (embedded in API for Sprint 0)
integrations/mock_connectors/  # Mock docs/git/artifact/issue connectors
packages/
  lifecycle-schemas/           # artifact_schemas.yaml
  prompt-contracts/            # agent_prompt_contracts.yaml
  tool-contracts/              # tool_gateway_policy.yaml
infra/                         # docker-compose, Dockerfile
tests/e2e/                     # End-to-end demo script
```

Specification artifacts remain at repo root (`openapi.yaml`, `database_schema.sql`, etc.).

## Quick start (local)

### Prerequisites

- Python 3.12+
- PostgreSQL 15+
- Node.js 20+ (for web console)

### 1. Database

```bash
# Example: create role/database (adjust for your environment)
sudo -u postgres psql -c "CREATE USER lifecycle WITH PASSWORD 'lifecycle' CREATEDB;"
sudo -u postgres psql -c "CREATE DATABASE lifecycle_os OWNER lifecycle;"
```

### 2. API

```bash
cp .env.example .env
make install
make migrate
make api
```

API: http://localhost:8000  
Health: http://localhost:8000/health  
OpenAPI: http://localhost:8000/docs

### 3. E2E demo

With API running:

```bash
make e2e
```

Flow: create application → start lifecycle run → mock `docs_reader` + `artifact_writer` via Tool Gateway → risk + approval → approve → read artifact content.

### 4. Web console (optional)

```bash
cd apps/web-console
npm install
npm run dev
```

Console: http://localhost:3000

### Docker Compose

```bash
docker compose -f infra/docker-compose.yml up --build
```

## Sprint 0 deliverables

- Monorepo scaffold per `repo_structure.txt`
- Alembic migration `001_initial` from `database_schema.sql`
- OpenAPI-aligned API stubs in `lifecycle-api`
- Mock Tool Gateway connectors with R0–R4 policy enforcement
- Structured JSON logging with `request_id` / `trace_id` propagation
- First end-to-end demo (`tests/e2e/demo_workflow.py`)

## Sprint 1

See `docs/implementation/sprint-1.md` for lifecycle core and Artifact Store v0.

## Original spec package

See root `README.md` for architecture documents, sprint backlog, and diagrams.

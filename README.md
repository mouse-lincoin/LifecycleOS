# LifecycleOS

# Agentic Application Lifecycle Platform MVP Package

This repository contains the MVP specification **and** the Sprint 0 implementation monorepo.

## Specification files (repo root)

- `agentic_application_lifecycle_mvp_implementation_spec.md`: human-readable MVP implementation specification.
- `database_schema.sql`: PostgreSQL MVP DDL (source for Alembic migration).
- `openapi.yaml`: MVP API contract.
- `artifact_schemas.yaml`: Agent output and artifact schema contract.
- `agent_prompt_contracts.yaml`: Prompt and quality gate contracts for the six MVP agents.
- `tool_gateway_policy.yaml`: R0-R4 tool risk policy and v0 connector definitions.
- `sprint_backlog.md`: 90-day MVP backlog.
- `repo_structure.txt`: proposed monorepo layout.

## Implementation (Sprint 0)

See `docs/implementation/sprint-0.md` for local setup, migration, API, mock connectors, and E2E demo.

Quick start:

```bash
make install && make migrate && make api
# in another terminal:
make e2e
```

Recommended next step after Sprint 0: implement Sprint 1 (full Application / LifecycleRun / Artifact Store persistence).

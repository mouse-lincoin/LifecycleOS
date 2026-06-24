# LifecycleOS

Agentic Application Lifecycle Platform MVP — specification and implementation monorepo (Sprint 0–5).

## Specification files (repo root)

- `agentic_application_lifecycle_mvp_implementation_spec.md`: human-readable MVP implementation specification.
- `database_schema.sql`: PostgreSQL MVP DDL (source for Alembic migration).
- `openapi.yaml`: MVP API contract.
- `artifact_schemas.yaml`: Agent output and artifact schema contract.
- `agent_prompt_contracts.yaml`: Prompt and quality gate contracts for the six MVP agents.
- `tool_gateway_policy.yaml`: R0-R4 tool risk policy and v0 connector definitions.
- `sprint_backlog.md`: 90-day MVP backlog.
- `repo_structure.txt`: proposed monorepo layout.

## Quick start

```bash
make install && make migrate && make api
# another terminal:
make seed
make e2e-sprint5   # pilot acceptance
```

## Documentation

| Audience | Guide |
|----------|-------|
| Operators / SRE | `docs/runbooks/operator-guide.md` |
| Engineers | `docs/implementation/developer-guide.md` |
| Product / reviewers | `docs/user-guide.md` |
| Sprint delivery notes | `docs/implementation/sprint-{0..5}.md` |

## Verification

```bash
make test          # integration tests (no live API)
make pilot-check   # migrate + seed + sprint5 E2E (API must be running for E2E)
```

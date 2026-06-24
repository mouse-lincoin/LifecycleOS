# Sprint 4: Evaluation and Risk Register

## Scope

- **EPIC-04-01 Eval v0**: Human scoring for four readiness metrics, persisted in `eval_results`, aggregated as `readiness_score` on lifecycle run detail.
- **EPIC-04-02 Risk Register**: List/filter risks by severity and status; Review flow shows blocking open high/critical risks; lifecycle approval blocked when configured.

## API

| Method | Path | Description |
|--------|------|-------------|
| POST | `/lifecycle-runs/{run_id}/evals` | Submit human score (0.0–1.0) |
| GET | `/lifecycle-runs/{run_id}/evals` | List eval results |
| GET | `/lifecycle-runs/{run_id}/readiness` | Readiness summary |
| GET | `/applications/{id}/risks` | Filter by `severity`, `status`, `lifecycle_run_id` |
| GET | `/applications/{id}/risks/blocking` | Open high/critical risks |

`GET /lifecycle-runs/{run_id}` now includes `readiness_score` and `eval_results`.

Lifecycle `lifecycle_review` approval is blocked when `block_approval_on_critical_risk=true` (default) and open high/critical risks exist for the run.

## Web Console

- `/review` — scoring form, readiness display, blocking risk warning, approve action
- `/risks` — application risk register with filters

## Verification

```bash
make install && make migrate
make test
make api   # separate terminal
make e2e-sprint4
```

## Test markers

- E2E blocking scenario uses input marker `__HIGH_RISK__` in mock agent executor to emit high-severity risks.

# Sprint 5: MVP Hardening and Pilot

## Scope

- **EPIC-05-01 Pilot readiness**: Idempotent demo seed, end-to-end acceptance workflow, failure-path tests.
- **EPIC-05-02 Pilot documentation**: Operator, developer, and user guides.

## Deliverables

| Item | Path |
|------|------|
| Demo seed script | `scripts/seed_demo.py` |
| Shared demo constants | `tests/e2e/fixtures/demo_data.py` |
| Pilot acceptance E2E | `tests/e2e/sprint5_workflow.py` |
| Failure-path integration tests | `tests/integration/test_sprint5_failure_paths.py` |
| Operator guide | `docs/runbooks/operator-guide.md` |
| Developer guide | `docs/implementation/developer-guide.md` |
| User guide | `docs/user-guide.md` |

## Makefile targets

```bash
make seed              # idempotent demo application
make seed-start-run    # seed + start lifecycle run
make e2e-sprint5       # pilot acceptance (happy + failure paths)
make e2e-all           # sprint1 through sprint5
make pilot-check       # migrate + seed + e2e-sprint5
```

## MVP acceptance mapping (spec §19)

`sprint5_workflow.py` exercises:

| # | Scenario | Test section |
|---|----------|--------------|
| 1–2 | Create app + input idea | `pilot_happy_path` |
| 3–5 | Start run, 6 agents, 6 artifacts | `pilot_happy_path` |
| 6–8 | Risks, approval queue, approve → issue | `pilot_happy_path` |
| 9 | Reject stops flow | `approval_rejection_path` |
| 10 | trace_id on run | `pilot_happy_path` |
| 11 | R3 not auto-executed | `pilot_happy_path` |
| 12 | Schema fail, no approval | `schema_failure_path` |

Additional: `tool_denial_path` (invalid params, unknown connector).

## Verification

```bash
make install && make migrate
make test
make api          # separate terminal
make pilot-check
```

## Demo application

- **Slug:** `demo-customer-support-portal`
- **Seed:** `make seed` or `python3 scripts/seed_demo.py --start-run`

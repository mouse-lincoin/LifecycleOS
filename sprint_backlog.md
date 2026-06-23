# Agentic Application Lifecycle Platform - MVP Sprint Backlog v0.1

## Sprint 0: Engineering foundation, 1 week

- EPIC-00-01: Create monorepo and development standards
  - TASK: Backend service skeleton with FastAPI, SQLAlchemy, Alembic, Pydantic.
  - TASK: Frontend skeleton with application list, lifecycle detail, artifact viewer placeholders.
  - TASK: Local docker-compose for PostgreSQL and object storage emulator.
  - Definition of done: developer can run API, DB migration, and UI locally.

- EPIC-00-02: Observability baseline
  - TASK: Structured JSON logging.
  - TASK: Request id, lifecycle_run_id, agent_run_id, trace_id propagation.
  - Definition of done: every API request and worker job emits correlated logs.

## Sprint 1: Lifecycle core, 2 weeks

- EPIC-01-01: Application and lifecycle records
  - TASK: Implement applications CRUD.
  - TASK: Implement lifecycle_records and lifecycle_runs persistence.
  - TASK: Implement fixed MVP phase transition list.
  - Definition of done: an application can start a lifecycle run and show current phase.

- EPIC-01-02: Artifact Store v0
  - TASK: Write artifacts to object storage or local filesystem.
  - TASK: Store artifact metadata, version, status, checksum.
  - TASK: Artifact viewer API.
  - Definition of done: PRD/architecture/test/release artifacts can be persisted and retrieved.

## Sprint 2: Agent runtime, 2 weeks

- EPIC-02-01: Agent Registry and contracts
  - TASK: Implement registry for PRD, Architecture, Engineering, QA, Release, Review agents.
  - TASK: Load prompt contracts from YAML.
  - TASK: Validate outputs against common_agent_output schema.
  - Definition of done: agent output failing schema creates a failed agent_run and no artifact promotion.

- EPIC-02-02: Orchestrator fixed workflow
  - TASK: Execute PRD -> Architecture -> Engineering -> QA -> Release -> Review.
  - TASK: Persist agent_runs and generated artifacts at each step.
  - TASK: Stop workflow on blocking failure.
  - Definition of done: raw requirement creates a lifecycle package with six agent runs.

## Sprint 3: Tool Gateway and approval, 2 weeks

- EPIC-03-01: Tool Gateway v0
  - TASK: Implement tool request schema validation.
  - TASK: Implement R0-R4 policy enforcement.
  - TASK: Implement docs_reader, git_reader stubs, artifact_writer, issue_creator.
  - Definition of done: R0/R1 executes automatically, R3/R4 creates approval or block.

- EPIC-03-02: Approval Queue
  - TASK: Approval list, detail, approve, reject APIs.
  - TASK: UI for approval review.
  - TASK: Audit event for decisions.
  - Definition of done: Review Agent can create approval and human can approve or reject.

## Sprint 4: Evaluation and review, 2 weeks

- EPIC-04-01: Eval v0
  - TASK: Human scoring form for PRD completeness, architecture executability, QA coverage, release readiness.
  - TASK: Store eval_results.
  - TASK: Show readiness score in lifecycle run detail.
  - Definition of done: every lifecycle package can be scored and compared.

- EPIC-04-02: Risk Register
  - TASK: Extract risks from agent output.
  - TASK: Create risks table records.
  - TASK: Show risks by severity and status.
  - Definition of done: Review page shows open high/critical risks and blocks approval if configured.

## Sprint 5: MVP hardening and pilot, 2 weeks

- EPIC-05-01: Pilot readiness
  - TASK: Seed demo application.
  - TASK: Add integration tests for end-to-end workflow.
  - TASK: Add failure path tests for malformed output, tool denial, approval rejection.
  - Definition of done: demo can run end-to-end reliably with deterministic sample input.

- EPIC-05-02: Pilot documentation
  - TASK: Write operator guide.
  - TASK: Write developer guide.
  - TASK: Write user guide for product/engineering reviewers.
  - Definition of done: first internal pilot can onboard without engineering support.

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import lifecycle_run_id_var, trace_id_var
from app.models import (
    AgentRun,
    Application,
    Approval,
    ApprovalStatus,
    AppStatus,
    Artifact,
    ArtifactStatus,
    AuditEvent,
    LifecyclePhase,
    LifecycleRecord,
    LifecycleRun,
    Risk,
    RiskSeverity,
    RiskStatus,
    RunStatus,
)
from app.schemas import CreateApplicationRequest
from app.services.tool_gateway import ToolGatewayService

settings = get_settings()


class ApplicationService:
    async def create(self, db: AsyncSession, payload: CreateApplicationRequest, created_by: str | None = None) -> Application:
        application = Application(
            slug=payload.slug,
            name=payload.name,
            description=payload.description,
            status=AppStatus.active,
            owners=payload.owners,
            created_by=created_by,
        )
        db.add(application)
        await db.flush()

        lifecycle_record = LifecycleRecord(
            application_id=application.id,
            current_phase=LifecyclePhase.idea,
            status=RunStatus.queued,
        )
        db.add(lifecycle_record)
        db.add(
            AuditEvent(
                application_id=application.id,
                actor_type="user",
                actor_id=created_by,
                event_type="application.created",
                subject_type="application",
                subject_id=application.id,
                event={"slug": application.slug, "name": application.name},
            )
        )
        await db.commit()
        await db.refresh(application)
        await db.refresh(lifecycle_record)
        application.lifecycle_record = lifecycle_record
        return application

    async def get(self, db: AsyncSession, application_id: UUID) -> Application | None:
        result = await db.execute(select(Application).where(Application.id == application_id))
        application = result.scalar_one_or_none()
        if application is None:
            return None
        record_result = await db.execute(
            select(LifecycleRecord).where(LifecycleRecord.application_id == application_id)
        )
        application.lifecycle_record = record_result.scalar_one_or_none()
        artifacts_result = await db.execute(
            select(Artifact)
            .where(Artifact.application_id == application_id)
            .order_by(Artifact.created_at.desc())
            .limit(5)
        )
        application.latest_artifacts = list(artifacts_result.scalars().all())  # type: ignore[attr-defined]
        return application

    async def list(self, db: AsyncSession, status: str | None = None) -> list[Application]:
        query = select(Application).order_by(Application.created_at.desc())
        if status:
            query = query.where(Application.status == AppStatus(status))
        result = await db.execute(query)
        return list(result.scalars().all())


class DemoWorkflowService:
    """Sprint 0 mock workflow: context read -> artifact write -> approval."""

    def __init__(self) -> None:
        self.tool_gateway = ToolGatewayService()

    async def start_run(
        self,
        db: AsyncSession,
        application: Application,
        input_text: str,
        input_refs: list[str],
        workflow_name: str,
        requested_by: str | None = None,
    ) -> LifecycleRun:
        trace_id = str(uuid4())
        trace_id_var.set(trace_id)
        lifecycle_run = LifecycleRun(
            application_id=application.id,
            workflow_name=workflow_name,
            input_text=input_text,
            input_refs=input_refs,
            requested_by=requested_by,
            status=RunStatus.running,
            current_step="prd_agent",
            trace_id=trace_id,
            started_at=datetime.now(UTC),
        )
        db.add(lifecycle_run)
        await db.flush()
        lifecycle_run_id_var.set(str(lifecycle_run.id))

        agent_run = AgentRun(
            lifecycle_run_id=lifecycle_run.id,
            application_id=application.id,
            agent_name="prd_agent",
            status=RunStatus.running,
            model="mock-v0",
            trace_id=trace_id,
            input_hash=hashlib.sha256(input_text.encode()).hexdigest(),
            prompt_version="0.1",
            started_at=datetime.now(UTC),
        )
        db.add(agent_run)
        await db.flush()

        await self.tool_gateway.execute_tool_request(
            db,
            application_id=application.id,
            lifecycle_run_id=lifecycle_run.id,
            agent_run_id=agent_run.id,
            tool_name="docs_reader",
            action="search_docs",
            input_params={"query_or_uri": input_text[:120]},
            requested_by=requested_by or "demo",
        )

        artifact_content = (
            f"# PRD Draft (Mock)\n\n"
            f"## Requirement\n{input_text}\n\n"
            f"## Generated by\nprd_agent mock connector pipeline\n"
        )
        write_result = await self.tool_gateway.execute_tool_request(
            db,
            application_id=application.id,
            lifecycle_run_id=lifecycle_run.id,
            agent_run_id=agent_run.id,
            tool_name="artifact_writer",
            action="write_artifact",
            input_params={
                "application_id": str(application.id),
                "artifact_type": "prd",
                "content": artifact_content,
            },
            requested_by=requested_by or "demo",
        )

        storage_uri = self._store_artifact_locally(application.id, "prd", artifact_content)
        artifact = Artifact(
            application_id=application.id,
            lifecycle_run_id=lifecycle_run.id,
            agent_run_id=agent_run.id,
            artifact_type="prd",
            version=1,
            title="PRD Draft v1",
            status=ArtifactStatus.draft,
            storage_uri=storage_uri,
            checksum_sha256=hashlib.sha256(artifact_content.encode()).hexdigest(),
            summary="Mock PRD generated via Sprint 0 demo workflow",
            created_by=requested_by,
        )
        db.add(artifact)

        risk = Risk(
            application_id=application.id,
            lifecycle_run_id=lifecycle_run.id,
            source_agent_run_id=agent_run.id,
            severity=RiskSeverity.medium,
            risk_type="scope_uncertainty",
            title="Requirement scope not fully validated",
            description="Mock review risk for Sprint 0 demo.",
            mitigation="Run human review before backlog creation.",
            status=RiskStatus.open,
        )
        db.add(risk)

        approval = Approval(
            application_id=application.id,
            lifecycle_run_id=lifecycle_run.id,
            approval_type="lifecycle_review",
            subject_type="lifecycle_run",
            subject_id=lifecycle_run.id,
            requested_by=requested_by,
            status=ApprovalStatus.pending,
            request_payload={"summary": "Mock review package ready"},
        )
        db.add(approval)

        agent_run.status = RunStatus.succeeded
        agent_run.completed_at = datetime.now(UTC)
        agent_run.output_summary = "Generated mock PRD and queued review approval"

        lifecycle_run.status = RunStatus.waiting_approval
        lifecycle_run.current_step = "review_agent"
        lifecycle_run.phase_to = LifecyclePhase.approved_backlog

        if application.lifecycle_record:
            application.lifecycle_record.current_phase = LifecyclePhase.requirement
            application.lifecycle_record.status = RunStatus.waiting_approval

        db.add(
            AuditEvent(
                application_id=application.id,
                actor_type="orchestrator",
                actor_id="demo_workflow_v0",
                event_type="lifecycle_run.waiting_approval",
                subject_type="lifecycle_run",
                subject_id=lifecycle_run.id,
                event={"trace_id": trace_id, "approval_pending": True},
            )
        )

        await db.commit()
        await db.refresh(lifecycle_run)
        return lifecycle_run

    def _store_artifact_locally(self, application_id: UUID, artifact_type: str, content: str) -> str:
        base = Path(settings.artifact_storage_path) / str(application_id) / artifact_type / "v1"
        base.mkdir(parents=True, exist_ok=True)
        path = base / "content.md"
        path.write_text(content, encoding="utf-8")
        return str(path.resolve())

    async def get_run_detail(self, db: AsyncSession, run_id: UUID) -> LifecycleRun | None:
        result = await db.execute(select(LifecycleRun).where(LifecycleRun.id == run_id))
        run = result.scalar_one_or_none()
        if run is None:
            return None

        agent_runs = await db.execute(select(AgentRun).where(AgentRun.lifecycle_run_id == run_id))
        artifacts = await db.execute(select(Artifact).where(Artifact.lifecycle_run_id == run_id))
        risks = await db.execute(select(Risk).where(Risk.lifecycle_run_id == run_id))
        approvals = await db.execute(select(Approval).where(Approval.lifecycle_run_id == run_id))

        run.agent_runs_list = list(agent_runs.scalars().all())  # type: ignore[attr-defined]
        run.artifacts_list = list(artifacts.scalars().all())  # type: ignore[attr-defined]
        run.risks_list = list(risks.scalars().all())  # type: ignore[attr-defined]
        run.approvals_list = list(approvals.scalars().all())  # type: ignore[attr-defined]
        return run

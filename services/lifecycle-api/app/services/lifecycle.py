from __future__ import annotations

import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

ROOT = Path(__file__).resolve().parents[4]
ORCH_PATH = ROOT / "services" / "orchestrator-worker"
if str(ORCH_PATH) not in sys.path:
    sys.path.insert(0, str(ORCH_PATH))

from orchestrator_worker.orchestrator import MvpOrchestrator  # noqa: E402

from app.models import (
    Application,
    AppStatus,
    AuditEvent,
    LifecyclePhase,
    LifecycleRecord,
    LifecycleRun,
    LifecycleTransition,
    RunStatus,
)
from app.schemas import CreateApplicationRequest, UpdateApplicationRequest
from app.services.artifact_store import ArtifactStoreService


class ApplicationService:
    async def create(
        self, db: AsyncSession, payload: CreateApplicationRequest, created_by: str | None = None
    ) -> Application:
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
            phase_index=0,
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

    async def update(
        self,
        db: AsyncSession,
        application_id: UUID,
        payload: UpdateApplicationRequest,
        updated_by: str | None = None,
    ) -> Application | None:
        application = await self._get_base(db, application_id)
        if application is None:
            return None

        if payload.name is not None:
            application.name = payload.name
        if payload.description is not None:
            application.description = payload.description
        if payload.owners is not None:
            application.owners = payload.owners
        if payload.status is not None:
            application.status = AppStatus(payload.status)

        application.updated_at = datetime.now(UTC)
        db.add(
            AuditEvent(
                application_id=application.id,
                actor_type="user",
                actor_id=updated_by,
                event_type="application.updated",
                subject_type="application",
                subject_id=application.id,
                event=payload.model_dump(exclude_none=True),
            )
        )
        await db.commit()
        await db.refresh(application)
        return application

    async def get(self, db: AsyncSession, application_id: UUID) -> Application | None:
        from app.domain.phase_machine import ARTIFACT_TYPES

        application = await self._get_base(db, application_id)
        if application is None:
            return None

        record_result = await db.execute(
            select(LifecycleRecord).where(LifecycleRecord.application_id == application_id)
        )
        application.lifecycle_record = record_result.scalar_one_or_none()

        artifact_store = ArtifactStoreService()
        application.latest_artifacts = await artifact_store.latest_by_types(  # type: ignore[attr-defined]
            db, application_id, list(ARTIFACT_TYPES)
        )
        return application

    async def list(self, db: AsyncSession, status: str | None = None) -> list[Application]:
        query = select(Application).order_by(Application.created_at.desc())
        if status:
            query = query.where(Application.status == AppStatus(status))
        result = await db.execute(query)
        return list(result.scalars().all())

    async def _get_base(self, db: AsyncSession, application_id: UUID) -> Application | None:
        result = await db.execute(select(Application).where(Application.id == application_id))
        return result.scalar_one_or_none()


class LifecycleWorkflowService:
    """Facade over MvpOrchestrator for API compatibility."""

    def __init__(self) -> None:
        self.orchestrator = MvpOrchestrator()

    async def start_run(
        self,
        db: AsyncSession,
        application: Application,
        input_text: str,
        input_refs: list[str],
        workflow_name: str,
        requested_by: str | None = None,
    ) -> LifecycleRun:
        result = await self.orchestrator.run(
            db, application, input_text, input_refs, workflow_name, requested_by
        )
        return result.lifecycle_run

    async def get_run_detail(self, db: AsyncSession, run_id: UUID) -> LifecycleRun | None:
        return await self.orchestrator.get_run_detail(db, run_id)

    async def list_transitions(self, db: AsyncSession, application_id: UUID) -> list[LifecycleTransition]:
        return await self.orchestrator.list_transitions(db, application_id)

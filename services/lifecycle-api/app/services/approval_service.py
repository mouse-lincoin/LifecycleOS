from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import (
    Approval,
    ApprovalStatus,
    AuditEvent,
    LifecycleRun,
    RunStatus,
    ToolRequest,
)
from app.services.tool_gateway import ToolGatewayService


class ApprovalService:
    def __init__(self) -> None:
        self.tool_gateway = ToolGatewayService()

    async def get(self, db: AsyncSession, approval_id: UUID) -> Approval | None:
        result = await db.execute(select(Approval).where(Approval.id == approval_id))
        return result.scalar_one_or_none()

    async def get_detail(self, db: AsyncSession, approval_id: UUID) -> tuple[Approval, ToolRequest | None, LifecycleRun | None]:
        approval = await self.get(db, approval_id)
        if approval is None:
            return None, None, None  # type: ignore[return-value]

        tool_request = None
        if approval.subject_type == "tool_request" and approval.subject_id:
            tool_request = await self.tool_gateway.get_tool_request(db, approval.subject_id)

        lifecycle_run = None
        if approval.lifecycle_run_id:
            run_result = await db.execute(
                select(LifecycleRun).where(LifecycleRun.id == approval.lifecycle_run_id)
            )
            lifecycle_run = run_result.scalar_one_or_none()

        return approval, tool_request, lifecycle_run

    async def approve(
        self,
        db: AsyncSession,
        approval_id: UUID,
        *,
        reason: str | None = None,
        decided_by: str | None = None,
    ) -> Approval:
        approval = await self.get(db, approval_id)
        if approval is None:
            raise LookupError("approval not found")
        if approval.status != ApprovalStatus.pending:
            raise ValueError("approval is not pending")

        if approval.approval_type == "lifecycle_review":
            settings = get_settings()
            if settings.block_approval_on_critical_risk:
                from app.services.risk_service import RiskService

                risk_service = RiskService(db)
                blocking = await risk_service.get_blocking_risks(
                    application_id=approval.application_id,
                    lifecycle_run_id=approval.lifecycle_run_id,
                )
                if blocking:
                    titles = ", ".join(r.title for r in blocking[:3])
                    raise ValueError(
                        f"approval blocked by {len(blocking)} open high/critical risk(s): {titles}"
                    )

        approval.status = ApprovalStatus.approved
        approval.decided_at = datetime.now(UTC)
        approval.approver = decided_by
        approval.decision_reason = reason

        db.add(
            AuditEvent(
                application_id=approval.application_id,
                actor_type="user",
                actor_id=decided_by,
                event_type="approval.approved",
                subject_type="approval",
                subject_id=approval.id,
                event={"reason": reason, "approval_type": approval.approval_type},
            )
        )

        if approval.approval_type == "lifecycle_review":
            await self._on_lifecycle_review_approved(db, approval, decided_by)
        elif approval.subject_type == "tool_request" and approval.subject_id:
            await self.tool_gateway.execute_approved_tool_request(
                db, approval.subject_id, decided_by=decided_by
            )

        await db.commit()
        await db.refresh(approval)
        return approval

    async def reject(
        self,
        db: AsyncSession,
        approval_id: UUID,
        *,
        reason: str | None = None,
        decided_by: str | None = None,
    ) -> Approval:
        approval = await self.get(db, approval_id)
        if approval is None:
            raise LookupError("approval not found")
        if approval.status != ApprovalStatus.pending:
            raise ValueError("approval is not pending")

        approval.status = ApprovalStatus.rejected
        approval.decided_at = datetime.now(UTC)
        approval.approver = decided_by
        approval.decision_reason = reason

        if approval.lifecycle_run_id:
            run_result = await db.execute(
                select(LifecycleRun).where(LifecycleRun.id == approval.lifecycle_run_id)
            )
            lifecycle_run = run_result.scalar_one_or_none()
            if lifecycle_run and lifecycle_run.status == RunStatus.waiting_approval:
                lifecycle_run.status = RunStatus.failed
                lifecycle_run.error_message = reason or "approval rejected"
                lifecycle_run.completed_at = datetime.now(UTC)

        if approval.subject_type == "tool_request" and approval.subject_id:
            tr = await self.tool_gateway.get_tool_request(db, approval.subject_id)
            if tr and tr.status == RunStatus.waiting_approval:
                tr.status = RunStatus.failed
                tr.error_message = reason or "tool approval rejected"

        db.add(
            AuditEvent(
                application_id=approval.application_id,
                actor_type="user",
                actor_id=decided_by,
                event_type="approval.rejected",
                subject_type="approval",
                subject_id=approval.id,
                event={"reason": reason, "approval_type": approval.approval_type},
            )
        )
        await db.commit()
        await db.refresh(approval)
        return approval

    async def _on_lifecycle_review_approved(
        self, db: AsyncSession, approval: Approval, decided_by: str | None
    ) -> None:
        if approval.lifecycle_run_id is None:
            return

        run_result = await db.execute(select(LifecycleRun).where(LifecycleRun.id == approval.lifecycle_run_id))
        lifecycle_run = run_result.scalar_one_or_none()
        if lifecycle_run is None:
            return

        payload = approval.request_payload or {}
        artifact_types = payload.get("artifact_types", [])
        title = f"Lifecycle package: {lifecycle_run.workflow_name}"
        body = f"Approved lifecycle run {lifecycle_run.id} with artifacts: {', '.join(artifact_types)}"

        await self.tool_gateway.execute_tool_request(
            db,
            application_id=approval.application_id,
            lifecycle_run_id=approval.lifecycle_run_id,
            tool_name="issue_creator",
            action="create_issue",
            input_params={
                "project_key": "ALM",
                "title": title,
                "body": body,
            },
            requested_by=decided_by or "reviewer",
        )

        lifecycle_run.status = RunStatus.succeeded
        lifecycle_run.completed_at = datetime.now(UTC)
        lifecycle_run.current_step = "approved"

        db.add(
            AuditEvent(
                application_id=approval.application_id,
                actor_type="orchestrator",
                actor_id="approval_service",
                event_type="lifecycle_run.approved",
                subject_type="lifecycle_run",
                subject_id=lifecycle_run.id,
                event={"approval_id": str(approval.id)},
            )
        )

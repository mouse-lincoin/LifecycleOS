from __future__ import annotations

import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from integrations.mock_connectors import CONNECTOR_REGISTRY  # noqa: E402

from app.models import (  # noqa: E402
    Approval,
    ApprovalStatus,
    AuditEvent,
    RunStatus,
    ToolRequest,
    ToolRiskLevel,
)
from app.services.tool_policy import ToolPolicyLoader
from app.services.tool_schemas import validate_tool_params


class ToolGatewayService:
    def __init__(self, policy_loader: ToolPolicyLoader | None = None) -> None:
        self.policy_loader = policy_loader or ToolPolicyLoader()

    def _validate_connector_policy(
        self, connector_policy, tool_name: str, action: str, params: dict[str, Any]
    ) -> str | None:
        if action not in connector_policy.allowed_actions:
            return f"action '{action}' not allowed for connector '{tool_name}'"
        for key in connector_policy.required_params:
            if key not in params:
                return f"missing required param: {key}"
        schema_errors = validate_tool_params(tool_name, action, params)
        if schema_errors:
            return "; ".join(schema_errors)
        return None

    async def execute_tool_request(
        self,
        db: AsyncSession,
        *,
        application_id: UUID,
        tool_name: str,
        action: str,
        input_params: dict[str, Any],
        lifecycle_run_id: UUID | None = None,
        agent_run_id: UUID | None = None,
        requested_by: str = "system",
    ) -> ToolRequest:
        try:
            connector_policy = self.policy_loader.get_connector(tool_name)
        except KeyError:
            return await self._fail_request(
                db,
                application_id=application_id,
                tool_name=tool_name,
                action=action,
                input_params=input_params,
                lifecycle_run_id=lifecycle_run_id,
                agent_run_id=agent_run_id,
                error=f"unknown connector: {tool_name}",
            )

        validation_error = self._validate_connector_policy(connector_policy, tool_name, action, input_params)
        risk_level = ToolRiskLevel(connector_policy.risk_level)

        tool_request = ToolRequest(
            application_id=application_id,
            lifecycle_run_id=lifecycle_run_id,
            agent_run_id=agent_run_id,
            tool_name=tool_name,
            action=action,
            risk_level=risk_level,
            status=RunStatus.queued,
            input_params=input_params,
        )
        db.add(tool_request)
        await db.flush()

        await self._audit(
            db,
            application_id=application_id,
            event_type="tool_request.created",
            subject_type="tool_request",
            subject_id=tool_request.id,
            payload={"tool_name": tool_name, "action": action, "risk_level": risk_level.value},
        )

        if validation_error:
            tool_request.status = RunStatus.failed
            tool_request.error_message = validation_error
            await self._audit(
                db,
                application_id=application_id,
                event_type="tool_request.validation_failed",
                subject_type="tool_request",
                subject_id=tool_request.id,
                payload={"error": validation_error},
            )
            await db.commit()
            return tool_request

        await self._audit(
            db,
            application_id=application_id,
            event_type="tool_request.validated",
            subject_type="tool_request",
            subject_id=tool_request.id,
            payload={"tool_name": tool_name, "action": action},
        )

        requires_approval = self.policy_loader.requires_approval_only(risk_level.value)
        tool_request.requires_approval = requires_approval

        if requires_approval:
            approval = Approval(
                application_id=application_id,
                lifecycle_run_id=lifecycle_run_id,
                approval_type=f"tool_{tool_name}_{action}",
                risk_level=risk_level,
                subject_type="tool_request",
                subject_id=tool_request.id,
                requested_by=requested_by,
                status=ApprovalStatus.pending,
                request_payload=input_params,
            )
            db.add(approval)
            await db.flush()
            tool_request.approval_id = approval.id
            tool_request.status = RunStatus.waiting_approval
            await self._audit(
                db,
                application_id=application_id,
                event_type="tool_request.waiting_approval",
                subject_type="tool_request",
                subject_id=tool_request.id,
                payload={"approval_id": str(approval.id), "risk_level": risk_level.value},
            )
            await db.commit()
            await db.refresh(tool_request)
            return tool_request

        if not self.policy_loader.should_execute(risk_level.value):
            tool_request.status = RunStatus.failed
            tool_request.error_message = f"execution blocked for risk level {risk_level.value}"
            await db.commit()
            return tool_request

        return await self._execute_connector(db, tool_request, requested_by)

    async def execute_approved_tool_request(
        self,
        db: AsyncSession,
        tool_request_id: UUID,
        *,
        decided_by: str | None = None,
    ) -> ToolRequest:
        result = await db.execute(select(ToolRequest).where(ToolRequest.id == tool_request_id))
        tool_request = result.scalar_one_or_none()
        if tool_request is None:
            raise ValueError("tool_request not found")

        risk = (
            tool_request.risk_level.value
            if hasattr(tool_request.risk_level, "value")
            else str(tool_request.risk_level)
        )
        if self.policy_loader.is_r4_blocked(risk):
            tool_request.error_message = "R4 execution blocked in MVP even after approval"
            tool_request.status = RunStatus.failed
            await self._audit(
                db,
                application_id=tool_request.application_id,
                event_type="tool_request.r4_blocked",
                subject_type="tool_request",
                subject_id=tool_request.id,
                payload={"decided_by": decided_by},
            )
            await db.commit()
            return tool_request

        if not self.policy_loader.can_execute_after_approval(risk):
            tool_request.error_message = f"tool risk {risk} cannot execute after approval in MVP"
            tool_request.status = RunStatus.failed
            await db.commit()
            return tool_request

        status = tool_request.status.value if hasattr(tool_request.status, "value") else str(tool_request.status)
        if status != RunStatus.waiting_approval.value and status != "waiting_approval":
            raise ValueError("tool_request is not waiting for approval execution")

        return await self._execute_connector(db, tool_request, decided_by or "approval")

    async def _execute_connector(
        self,
        db: AsyncSession,
        tool_request: ToolRequest,
        actor: str,
    ) -> ToolRequest:
        connector = CONNECTOR_REGISTRY.get(tool_request.tool_name)
        if connector is None:
            tool_request.status = RunStatus.failed
            tool_request.error_message = f"connector not found: {tool_request.tool_name}"
            await db.commit()
            return tool_request

        tool_request.status = RunStatus.running
        result = await connector.execute(tool_request.action, tool_request.input_params)
        if result.success:
            tool_request.status = RunStatus.succeeded
            tool_request.result_ref = result.result_ref
            tool_request.executed_at = datetime.now(UTC)
            await self._audit(
                db,
                application_id=tool_request.application_id,
                event_type="tool_request.executed",
                subject_type="tool_request",
                subject_id=tool_request.id,
                payload={"result_ref": result.result_ref, "actor": actor},
            )
        else:
            tool_request.status = RunStatus.failed
            tool_request.error_message = result.error
            await self._audit(
                db,
                application_id=tool_request.application_id,
                event_type="tool_request.failed",
                subject_type="tool_request",
                subject_id=tool_request.id,
                payload={"error": result.error},
            )

        await db.commit()
        await db.refresh(tool_request)
        return tool_request

    async def _fail_request(
        self,
        db: AsyncSession,
        *,
        application_id: UUID,
        tool_name: str,
        action: str,
        input_params: dict,
        lifecycle_run_id: UUID | None,
        agent_run_id: UUID | None,
        error: str,
    ) -> ToolRequest:
        tool_request = ToolRequest(
            application_id=application_id,
            lifecycle_run_id=lifecycle_run_id,
            agent_run_id=agent_run_id,
            tool_name=tool_name,
            action=action,
            risk_level=ToolRiskLevel.R4,
            status=RunStatus.failed,
            input_params=input_params,
            error_message=error,
        )
        db.add(tool_request)
        await db.commit()
        await db.refresh(tool_request)
        return tool_request

    async def get_tool_request(self, db: AsyncSession, tool_request_id: UUID) -> ToolRequest | None:
        result = await db.execute(select(ToolRequest).where(ToolRequest.id == tool_request_id))
        return result.scalar_one_or_none()

    async def list_tool_requests(
        self,
        db: AsyncSession,
        *,
        application_id: UUID | None = None,
        lifecycle_run_id: UUID | None = None,
    ) -> list[ToolRequest]:
        query = select(ToolRequest).order_by(ToolRequest.created_at.desc())
        if application_id:
            query = query.where(ToolRequest.application_id == application_id)
        if lifecycle_run_id:
            query = query.where(ToolRequest.lifecycle_run_id == lifecycle_run_id)
        result = await db.execute(query)
        return list(result.scalars().all())

    async def _audit(
        self,
        db: AsyncSession,
        *,
        application_id: UUID,
        event_type: str,
        subject_type: str,
        subject_id: UUID,
        payload: dict[str, Any],
    ) -> None:
        db.add(
            AuditEvent(
                application_id=application_id,
                actor_type="tool_gateway",
                actor_id="tool_gateway_v0",
                event_type=event_type,
                subject_type=subject_type,
                subject_id=subject_id,
                event=payload,
            )
        )

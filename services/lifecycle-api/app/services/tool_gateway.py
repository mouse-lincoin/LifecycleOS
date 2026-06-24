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


class ToolGatewayService:
    def __init__(self, policy_loader: ToolPolicyLoader | None = None) -> None:
        self.policy_loader = policy_loader or ToolPolicyLoader()

    def _validate_params(self, connector_policy, action: str, params: dict[str, Any]) -> str | None:
        if action not in connector_policy.allowed_actions:
            return f"action '{action}' not allowed for connector"
        for key in connector_policy.required_params:
            if key not in params:
                return f"missing required param: {key}"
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
        connector_policy = self.policy_loader.get_connector(tool_name)
        validation_error = self._validate_params(connector_policy, action, input_params)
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
            await db.commit()
            return tool_request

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
            return tool_request

        if not self.policy_loader.should_execute(risk_level.value):
            tool_request.status = RunStatus.failed
            tool_request.error_message = f"execution blocked for risk level {risk_level.value}"
            await db.commit()
            return tool_request

        connector = CONNECTOR_REGISTRY.get(tool_name)
        if connector is None:
            tool_request.status = RunStatus.failed
            tool_request.error_message = f"connector not found: {tool_name}"
            await db.commit()
            return tool_request

        tool_request.status = RunStatus.running
        result = await connector.execute(action, input_params)
        if result.success:
            tool_request.status = RunStatus.succeeded
            tool_request.result_ref = result.result_ref
            tool_request.executed_at = datetime.now(UTC)
            await self._audit(
                db,
                application_id=application_id,
                event_type="tool_request.executed",
                subject_type="tool_request",
                subject_id=tool_request.id,
                payload={"result_ref": result.result_ref, "connector": tool_name},
            )
        else:
            tool_request.status = RunStatus.failed
            tool_request.error_message = result.error
            await self._audit(
                db,
                application_id=application_id,
                event_type="tool_request.failed",
                subject_type="tool_request",
                subject_id=tool_request.id,
                payload={"error": result.error},
            )

        await db.commit()
        await db.refresh(tool_request)
        return tool_request

    async def list_tool_requests(self, db: AsyncSession, lifecycle_run_id: UUID) -> list[ToolRequest]:
        result = await db.execute(
            select(ToolRequest).where(ToolRequest.lifecycle_run_id == lifecycle_run_id)
        )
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

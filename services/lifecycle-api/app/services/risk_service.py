"""Risk register — list, filter, and approval-blocking checks."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Risk

BLOCKING_SEVERITIES = frozenset({"high", "critical"})
BLOCKING_STATUSES = frozenset({"open", "mitigating"})


class RiskService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_risks(
        self,
        *,
        application_id: uuid.UUID | None = None,
        lifecycle_run_id: uuid.UUID | None = None,
        severity: str | None = None,
        status: str | None = None,
    ) -> list[Risk]:
        stmt = select(Risk).order_by(Risk.created_at.desc())
        if application_id is not None:
            stmt = stmt.where(Risk.application_id == application_id)
        if lifecycle_run_id is not None:
            stmt = stmt.where(Risk.lifecycle_run_id == lifecycle_run_id)
        if severity is not None:
            stmt = stmt.where(Risk.severity == severity)
        if status is not None:
            stmt = stmt.where(Risk.status == status)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_blocking_risks(
        self,
        *,
        application_id: uuid.UUID,
        lifecycle_run_id: uuid.UUID | None = None,
    ) -> list[Risk]:
        risks = await self.list_risks(
            application_id=application_id,
            lifecycle_run_id=lifecycle_run_id,
        )
        return [
            r
            for r in risks
            if self._severity_value(r.severity) in BLOCKING_SEVERITIES
            and self._status_value(r.status) in BLOCKING_STATUSES
        ]

    async def blocking_summary(
        self,
        *,
        application_id: uuid.UUID,
        lifecycle_run_id: uuid.UUID | None = None,
    ) -> dict[str, Any]:
        blocking = await self.get_blocking_risks(
            application_id=application_id,
            lifecycle_run_id=lifecycle_run_id,
        )
        return {
            "application_id": str(application_id),
            "lifecycle_run_id": str(lifecycle_run_id) if lifecycle_run_id else None,
            "blocking_count": len(blocking),
            "blocks_approval": len(blocking) > 0,
            "risks": [self._serialize(r) for r in blocking],
        }

    @staticmethod
    def _severity_value(value: Any) -> str:
        return value.value if hasattr(value, "value") else str(value)

    @staticmethod
    def _status_value(value: Any) -> str:
        return value.value if hasattr(value, "value") else str(value)

    @staticmethod
    def _serialize(row: Risk) -> dict[str, Any]:
        return {
            "id": str(row.id),
            "application_id": str(row.application_id),
            "lifecycle_run_id": str(row.lifecycle_run_id) if row.lifecycle_run_id else None,
            "risk_type": row.risk_type,
            "title": row.title,
            "description": row.description,
            "mitigation": row.mitigation,
            "severity": RiskService._severity_value(row.severity),
            "status": RiskService._status_value(row.status),
            "owner": row.owner,
            "created_at": row.created_at.isoformat(),
        }

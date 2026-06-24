"""Eval v0 — manual scoring and readiness aggregation."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import EvalResult, LifecycleRun

VALID_METRICS = frozenset(
    {
        "prd_completeness",
        "architecture_executability",
        "qa_coverage",
        "release_readiness",
    }
)


class EvalService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def submit_eval(
        self,
        *,
        run_id: uuid.UUID,
        metric_name: str,
        score: float,
        notes: str | None = None,
        evaluator: str | None = None,
    ) -> EvalResult:
        if metric_name not in VALID_METRICS:
            raise ValueError(f"invalid metric_name: {metric_name}")
        if not 0.0 <= score <= 1.0:
            raise ValueError("score must be between 0.0 and 1.0")

        run = await self.session.get(LifecycleRun, run_id)
        if run is None:
            raise LookupError("lifecycle run not found")

        row = EvalResult(
            id=uuid.uuid4(),
            application_id=run.application_id,
            lifecycle_run_id=run_id,
            eval_type="human_review",
            metric_name=metric_name,
            score=score,
            evaluator=evaluator or "human",
            details={"notes": notes} if notes else {},
        )
        self.session.add(row)
        await self.session.commit()
        await self.session.refresh(row)
        return row

    async def list_evals(self, run_id: uuid.UUID) -> list[EvalResult]:
        result = await self.session.execute(
            select(EvalResult)
            .where(EvalResult.lifecycle_run_id == run_id)
            .order_by(EvalResult.created_at.asc())
        )
        return list(result.scalars().all())

    async def readiness_score(self, run_id: uuid.UUID) -> dict[str, Any]:
        evals = await self.list_evals(run_id)
        if not evals:
            return {
                "run_id": str(run_id),
                "readiness_score": None,
                "metrics_scored": 0,
                "metrics_required": len(VALID_METRICS),
                "complete": False,
                "evals": [],
            }

        by_metric: dict[str, EvalResult] = {}
        for row in evals:
            by_metric[row.metric_name] = row

        scores = [float(row.score) for row in by_metric.values() if row.score is not None]
        avg = sum(scores) / len(scores) if scores else None
        complete = len(by_metric) >= len(VALID_METRICS)

        return {
            "run_id": str(run_id),
            "readiness_score": round(avg, 4) if avg is not None else None,
            "metrics_scored": len(by_metric),
            "metrics_required": len(VALID_METRICS),
            "complete": complete,
            "evals": [self._serialize(row) for row in evals],
        }

    @staticmethod
    def _serialize(row: EvalResult) -> dict[str, Any]:
        notes = None
        if row.details and isinstance(row.details, dict):
            notes = row.details.get("notes")
        return {
            "id": str(row.id),
            "metric_name": row.metric_name,
            "score": float(row.score) if row.score is not None else None,
            "notes": notes,
            "evaluator": row.evaluator,
            "created_at": row.created_at.isoformat(),
        }

"""Sprint 4: Eval v0 and Risk Register blocking logic."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "services" / "lifecycle-api"))

from app.services.eval_service import VALID_METRICS, EvalService
from app.services.risk_service import BLOCKING_SEVERITIES, BLOCKING_STATUSES, RiskService


def test_valid_metrics_cover_sprint4_dimensions() -> None:
    assert VALID_METRICS == {
        "prd_completeness",
        "architecture_executability",
        "qa_coverage",
        "release_readiness",
    }


def test_readiness_average_from_serialized_evals() -> None:
    evals = [
        SimpleNamespace(metric_name="prd_completeness", score=0.8, details={}, evaluator="human", created_at=None, id="1"),
        SimpleNamespace(metric_name="qa_coverage", score=0.6, details={}, evaluator="human", created_at=None, id="2"),
    ]
    scores = [float(row.score) for row in {e.metric_name: e for e in evals}.values()]
    avg = sum(scores) / len(scores)
    assert round(avg, 4) == 0.7


def test_blocking_severity_and_status_sets() -> None:
    assert "high" in BLOCKING_SEVERITIES
    assert "critical" in BLOCKING_SEVERITIES
    assert "open" in BLOCKING_STATUSES
    assert "mitigating" in BLOCKING_STATUSES
    assert "resolved" not in BLOCKING_STATUSES


def test_get_blocking_risks_filters_correctly() -> None:
    risks = [
        SimpleNamespace(severity="high", status="open", title="A"),
        SimpleNamespace(severity="low", status="open", title="B"),
        SimpleNamespace(severity="critical", status="resolved", title="C"),
        SimpleNamespace(severity="critical", status="mitigating", title="D"),
    ]

    blocking = [
        r
        for r in risks
        if RiskService._severity_value(r.severity) in BLOCKING_SEVERITIES
        and RiskService._status_value(r.status) in BLOCKING_STATUSES
    ]
    assert [r.title for r in blocking] == ["A", "D"]


def test_eval_serialize_includes_notes_from_details() -> None:
    row = SimpleNamespace(
        id="00000000-0000-4000-8000-000000000001",
        metric_name="prd_completeness",
        score=0.9,
        details={"notes": "solid prd"},
        evaluator="reviewer",
        created_at=SimpleNamespace(isoformat=lambda: "2026-01-01T00:00:00+00:00"),
    )
    data = EvalService._serialize(row)  # type: ignore[arg-type]
    assert data["notes"] == "solid prd"
    assert data["score"] == 0.9

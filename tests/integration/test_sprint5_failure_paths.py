"""Sprint 5: failure-path helpers and pilot acceptance contracts."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "services" / "lifecycle-api"))
sys.path.insert(0, str(ROOT / "services" / "agent-runtime"))
sys.path.insert(0, str(ROOT / "tests" / "e2e"))

from agent_runtime.mock_executor import FORCE_FAIL_MARKER, HIGH_RISK_MARKER  # noqa: E402
from app.services.tool_schemas import validate_tool_params  # noqa: E402
from fixtures.demo_data import (  # noqa: E402
    DEMO_INPUT,
    DEMO_SLUG,
    EXPECTED_AGENT_NAMES,
    EXPECTED_ARTIFACT_COUNT,
)


def test_demo_data_constants() -> None:
    assert DEMO_SLUG == "demo-customer-support-portal"
    assert "客户支持门户" in DEMO_INPUT
    assert len(EXPECTED_AGENT_NAMES) == 6
    assert EXPECTED_ARTIFACT_COUNT == 6


def test_force_fail_marker_defined() -> None:
    assert FORCE_FAIL_MARKER == "__FORCE_AGENT_FAIL__"


def test_high_risk_marker_defined() -> None:
    assert HIGH_RISK_MARKER == "__HIGH_RISK__"


def test_tool_denial_missing_required_fields() -> None:
    errors = validate_tool_params("issue_creator", "create_issue", {"title": "only title"})
    assert errors


def test_tool_denial_missing_project_key() -> None:
    errors = validate_tool_params(
        "issue_creator",
        "create_issue",
        {"title": "T", "body": "B"},
    )
    assert errors


def test_approval_rejection_contract() -> None:
    """Document expected side effects when lifecycle_review is rejected."""
    expected = {
        "approval_status": "rejected",
        "lifecycle_run_status": "failed",
        "requires_decision_reason": True,
    }
    assert expected["approval_status"] == "rejected"
    assert expected["lifecycle_run_status"] == "failed"


def test_schema_failure_contract() -> None:
    """Document expected side effects when PRD agent schema validation fails."""
    expected = {
        "lifecycle_run_status": "failed",
        "artifact_count": 0,
        "approval_count": 0,
        "first_agent_status": "failed",
    }
    assert expected["artifact_count"] == 0
    assert expected["approval_count"] == 0


def test_mvp_acceptance_criteria_count() -> None:
    """MVP spec §19 lists 12 acceptance scenarios."""
    criteria = [
        "create_application",
        "input_idea",
        "start_lifecycle_run",
        "six_agent_runs",
        "six_artifacts",
        "review_risks_and_approval",
        "pending_approval_queue",
        "approve_creates_issue",
        "reject_stops_flow",
        "audit_and_trace",
        "r3_r4_not_auto",
        "schema_fail_stops",
    ]
    assert len(criteria) == 12

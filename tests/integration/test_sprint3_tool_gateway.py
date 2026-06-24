"""Sprint 3: Tool Gateway policy and schema validation."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "services" / "lifecycle-api"))

from app.services.tool_policy import ToolPolicyLoader
from app.services.tool_schemas import validate_tool_params


def test_r0_r1_auto_execute() -> None:
    policy = ToolPolicyLoader()
    assert policy.should_execute("R0")
    assert policy.should_execute("R1")
    assert policy.should_execute("R2")


def test_r3_requires_approval_not_auto() -> None:
    policy = ToolPolicyLoader()
    assert policy.requires_approval_only("R3")
    assert not policy.should_execute("R3")
    assert policy.can_execute_after_approval("R3")


def test_r4_blocked_even_after_approval() -> None:
    policy = ToolPolicyLoader()
    assert policy.requires_approval_only("R4")
    assert policy.is_r4_blocked("R4")
    assert not policy.can_execute_after_approval("R4")


def test_schema_validation_rejects_missing_fields() -> None:
    errors = validate_tool_params("issue_creator", "create_issue", {"title": "only title"})
    assert errors


def test_schema_validation_accepts_issue_creator() -> None:
    errors = validate_tool_params(
        "issue_creator",
        "create_issue",
        {"project_key": "ALM", "title": "T", "body": "B"},
    )
    assert not errors


def test_ci_deployer_schema() -> None:
    errors = validate_tool_params(
        "ci_deployer",
        "trigger_staging_deploy",
        {"application_id": "app-1", "environment": "staging"},
    )
    assert not errors

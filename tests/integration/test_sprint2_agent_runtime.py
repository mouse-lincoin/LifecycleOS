"""Sprint 2: agent registry, schema validation, orchestrator failure path."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "packages" / "lifecycle-schemas"))
sys.path.insert(0, str(ROOT / "services" / "agent-runtime"))

from agent_runtime.mock_executor import FORCE_FAIL_MARKER, MockAgentExecutor
from agent_runtime.registry import AgentRegistry
from agent_runtime.validator import AgentOutputValidator


def test_registry_lists_six_agents() -> None:
    registry = AgentRegistry()
    agents = registry.list_agents()
    assert len(agents) == 6
    names = {a.name for a in agents}
    assert names == {
        "prd_agent",
        "architecture_agent",
        "engineering_agent",
        "qa_agent",
        "release_agent",
        "review_agent",
    }


def test_validator_accepts_valid_output() -> None:
    validator = AgentOutputValidator()
    payload = {
        "status": "pass",
        "lifecycle_phase": "requirement",
        "artifact_type": "prd",
        "summary": "Valid summary",
        "risks": [
            {
                "severity": "low",
                "type": "scope",
                "title": "T",
                "mitigation": "M",
            }
        ],
        "next_actions": [{"action": "Review", "owner": "product"}],
    }
    result = validator.validate(payload)
    assert result.valid
    assert result.output is not None
    assert result.output.status == "pass"


def test_validator_rejects_invalid_summary_length() -> None:
    validator = AgentOutputValidator()
    payload = {
        "status": "pass",
        "lifecycle_phase": "requirement",
        "artifact_type": "prd",
        "summary": "x" * 1300,
        "risks": [],
        "next_actions": [],
    }
    result = validator.validate(payload)
    assert not result.valid
    assert result.errors


def test_mock_executor_force_fail_produces_invalid_output() -> None:
    executor = MockAgentExecutor()
    result = executor.execute(
        "prd_agent",
        input_text=f"demo {FORCE_FAIL_MARKER}",
        application_name="Demo",
        lifecycle_run_id="run-1",
        agent_run_id="agent-1",
    )
    validation = AgentOutputValidator().validate(result.raw_output)
    assert not validation.valid

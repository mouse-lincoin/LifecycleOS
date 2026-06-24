#!/usr/bin/env python3
"""Sprint 5 pilot acceptance: happy path, failure paths, and MVP criteria."""

from __future__ import annotations

import asyncio
import sys
import uuid
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "e2e"))

from fixtures.demo_data import (  # noqa: E402
    API_BASE,
    DEMO_INPUT,
    DEMO_WORKFLOW,
    EXPECTED_AGENT_NAMES,
    EXPECTED_ARTIFACT_COUNT,
    FORCE_FAIL_MARKER,
)

EXPECTED_AGENTS = EXPECTED_AGENT_NAMES


async def pilot_happy_path(client: httpx.AsyncClient) -> None:
    """Maps to MVP acceptance criteria #1–#8, #10–#11."""
    slug = f"pilot-{uuid.uuid4().hex[:8]}"
    app = (
        await client.post(
            "/applications",
            json={"slug": slug, "name": "Pilot Acceptance App", "owners": {"product": "pilot"}},
        )
    ).json()
    print(f"[happy 1/8] created application: {app['id']}")

    run = (
        await client.post(
            f"/applications/{app['id']}/lifecycle-runs",
            json={"input_text": DEMO_INPUT, "workflow_name": DEMO_WORKFLOW},
        )
    ).json()
    assert run["status"] == "waiting_approval"
    assert run.get("trace_id")
    print(f"[happy 2/8] lifecycle run started: {run['id']} trace={run['trace_id']}")

    detail = (await client.get(f"/lifecycle-runs/{run['id']}")).json()
    assert len(detail["agent_runs"]) == len(EXPECTED_AGENTS)
    assert {ar["agent_name"] for ar in detail["agent_runs"]} == EXPECTED_AGENTS
    assert all(ar["status"] == "succeeded" for ar in detail["agent_runs"])
    print(f"[happy 3/8] six agent_runs generated")

    assert len(detail["artifacts"]) == EXPECTED_ARTIFACT_COUNT
    print(f"[happy 4/8] six artifacts generated")

    assert len(detail["risks"]) >= 1
    assert len(detail["approvals"]) >= 1
    assert detail["approvals"][0]["approval_type"] == "lifecycle_review"
    print(f"[happy 5/8] risks={len(detail['risks'])} approval pending")

    pending = (await client.get("/approvals", params={"status": "pending"})).json()["items"]
    assert any(a["id"] == detail["approvals"][0]["id"] for a in pending)
    print("[happy 6/8] approval visible in queue")

    r3 = (
        await client.post(
            "/tool-requests",
            json={
                "application_id": app["id"],
                "tool_name": "ci_deployer",
                "action": "trigger_staging_deploy",
                "input_params": {"application_id": app["id"], "environment": "staging"},
            },
        )
    ).json()
    assert r3["status"] == "waiting_approval"
    print("[happy 7/8] R3 tool not auto-executed")

    approval_id = detail["approvals"][0]["id"]
    await client.post(
        f"/approvals/{approval_id}/approve",
        json={"reason": "pilot acceptance", "decided_by": "pilot-reviewer"},
    )
    run_after = (await client.get(f"/lifecycle-runs/{run['id']}")).json()
    assert run_after["status"] == "succeeded"
    tools = (await client.get("/tool-requests", params={"lifecycle_run_id": run["id"]})).json()["items"]
    issues = [t for t in tools if t["tool_name"] == "issue_creator" and t["status"] == "succeeded"]
    assert issues
    print(f"[happy 8/8] approved → issue created: {issues[0]['result_ref']}")


async def schema_failure_path(client: httpx.AsyncClient) -> None:
    """Acceptance #12: malformed agent output stops before approval."""
    slug = f"pilot-fail-schema-{uuid.uuid4().hex[:8]}"
    app_id = (
        await client.post("/applications", json={"slug": slug, "name": "Schema Fail"})
    ).json()["id"]

    run = (
        await client.post(
            f"/applications/{app_id}/lifecycle-runs",
            json={"input_text": f"{DEMO_INPUT} {FORCE_FAIL_MARKER}"},
        )
    ).json()
    assert run["status"] == "failed"

    detail = (await client.get(f"/lifecycle-runs/{run['id']}")).json()
    assert len(detail["artifacts"]) == 0
    assert detail["agent_runs"][0]["status"] == "failed"
    assert not detail["approvals"]
    print("[failure-schema] run failed at first agent, no approval created")


async def tool_denial_path(client: httpx.AsyncClient) -> None:
    """Tool Gateway rejects invalid params."""
    slug = f"pilot-fail-tool-{uuid.uuid4().hex[:8]}"
    app_id = (
        await client.post("/applications", json={"slug": slug, "name": "Tool Denial"})
    ).json()["id"]

    denied = (
        await client.post(
            "/tool-requests",
            json={
                "application_id": app_id,
                "tool_name": "issue_creator",
                "action": "create_issue",
                "input_params": {"title": "missing body and project_key"},
            },
        )
    ).json()
    assert denied["status"] == "failed"
    assert denied.get("error_message")
    print(f"[failure-tool] tool denied: {denied['error_message'][:80]}")

    unknown = (
        await client.post(
            "/tool-requests",
            json={
                "application_id": app_id,
                "tool_name": "nonexistent_connector",
                "action": "noop",
                "input_params": {},
            },
        )
    ).json()
    assert unknown["status"] == "failed"
    assert "unknown" in (unknown.get("error_message") or "").lower()
    print("[failure-tool] unknown connector denied")


async def approval_rejection_path(client: httpx.AsyncClient) -> None:
    """Acceptance #9: rejection records reason and stops flow."""
    slug = f"pilot-reject-{uuid.uuid4().hex[:8]}"
    app_id = (
        await client.post("/applications", json={"slug": slug, "name": "Reject Path"})
    ).json()["id"]

    run = (
        await client.post(
            f"/applications/{app_id}/lifecycle-runs",
            json={"input_text": DEMO_INPUT},
        )
    ).json()
    assert run["status"] == "waiting_approval"

    detail = (await client.get(f"/lifecycle-runs/{run['id']}")).json()
    approval_id = detail["approvals"][0]["id"]
    reason = "requirements incomplete for pilot"

    rejected = (
        await client.post(
            f"/approvals/{approval_id}/reject",
            json={"reason": reason, "decided_by": "pilot-reviewer"},
        )
    ).json()
    assert rejected["status"] == "rejected"

    rejected_detail = (await client.get(f"/approvals/{approval_id}")).json()
    assert rejected_detail["decision_reason"] == reason

    run_after = (await client.get(f"/lifecycle-runs/{run['id']}")).json()
    assert run_after["status"] == "failed"
    assert reason in (run_after.get("error_message") or "")
    print("[failure-reject] approval rejected, lifecycle run failed")


async def main() -> None:
    async with httpx.AsyncClient(base_url=API_BASE, timeout=120.0) as client:
        health = await client.get("/health")
        health.raise_for_status()
        await pilot_happy_path(client)
        await schema_failure_path(client)
        await tool_denial_path(client)
        await approval_rejection_path(client)
    print("Sprint 5 pilot acceptance completed successfully.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except httpx.HTTPError as exc:
        print(f"Sprint 5 E2E failed: {exc}", file=sys.stderr)
        sys.exit(1)

#!/usr/bin/env python3
"""Sprint 0 end-to-end demo: application -> lifecycle run -> mock connectors -> approval."""

from __future__ import annotations

import asyncio
import sys
import uuid
from pathlib import Path

import httpx

API_BASE = "http://localhost:8000"
DEMO_INPUT = (
    "我们希望做一个客户支持门户，帮助企业客户自助查询工单和知识库。"
)


async def run_demo() -> None:
    async with httpx.AsyncClient(base_url=API_BASE, timeout=30.0) as client:
        health = await client.get("/health")
        health.raise_for_status()
        print(f"[1/6] health: {health.json()}")

        slug = f"customer-support-portal-{uuid.uuid4().hex[:8]}"
        app_resp = await client.post(
            "/applications",
            json={
                "slug": slug,
                "name": "Customer Support Portal",
                "description": "Sprint 0 demo application",
                "owners": {"product": "demo-user"},
            },
        )
        app_resp.raise_for_status()
        application = app_resp.json()
        app_id = application["id"]
        print(f"[2/6] created application: {app_id}")

        run_resp = await client.post(
            f"/applications/{app_id}/lifecycle-runs",
            json={
                "input_text": DEMO_INPUT,
                "input_refs": [],
                "workflow_name": "mvp_requirement_to_backlog",
            },
        )
        run_resp.raise_for_status()
        lifecycle_run = run_resp.json()
        run_id = lifecycle_run["id"]
        print(
            f"[3/6] started lifecycle run: {run_id} "
            f"status={lifecycle_run['status']} trace_id={lifecycle_run.get('trace_id')}"
        )

        detail_resp = await client.get(f"/lifecycle-runs/{run_id}")
        detail_resp.raise_for_status()
        detail = detail_resp.json()
        print(
            f"[4/6] run detail: agents={len(detail['agent_runs'])} "
            f"artifacts={len(detail['artifacts'])} risks={len(detail['risks'])} "
            f"approvals={len(detail['approvals'])}"
        )

        assert detail["status"] == "waiting_approval", "expected waiting_approval"
        assert len(detail["artifacts"]) >= 1, "expected at least one artifact"
        assert len(detail["approvals"]) >= 1, "expected at least one approval"

        approvals_resp = await client.get("/approvals", params={"status": "pending"})
        approvals_resp.raise_for_status()
        pending = approvals_resp.json()["items"]
        assert any(item["id"] == detail["approvals"][0]["id"] for item in pending)
        print(f"[5/6] pending approvals: {len(pending)}")

        approval_id = detail["approvals"][0]["id"]
        approve_resp = await client.post(
            f"/approvals/{approval_id}/approve",
            json={"reason": "Sprint 0 demo approval", "decided_by": "demo-reviewer"},
        )
        approve_resp.raise_for_status()
        approved = approve_resp.json()
        assert approved["status"] == "approved"
        print(f"[6/6] approved lifecycle package: {approval_id}")

        artifact_id = detail["artifacts"][0]["id"]
        artifact_resp = await client.get(f"/artifacts/{artifact_id}")
        artifact_resp.raise_for_status()
        artifact = artifact_resp.json()
        assert artifact.get("content"), "artifact content should be available"
        print("E2E demo completed successfully.")


if __name__ == "__main__":
    try:
        asyncio.run(run_demo())
    except httpx.HTTPError as exc:
        print(f"E2E demo failed: {exc}", file=sys.stderr)
        sys.exit(1)

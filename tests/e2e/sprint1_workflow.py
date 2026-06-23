#!/usr/bin/env python3
"""Sprint 1 end-to-end: application CRUD, six-artifact lifecycle, artifact viewer."""

from __future__ import annotations

import asyncio
import sys
import uuid

import httpx

API_BASE = "http://localhost:8000"
DEMO_INPUT = "我们希望做一个客户支持门户，帮助企业客户自助查询工单和知识库。"
EXPECTED_ARTIFACTS = {
    "prd",
    "architecture_design",
    "engineering_plan",
    "test_plan",
    "release_plan",
    "review_summary",
}


async def run_demo() -> None:
    async with httpx.AsyncClient(base_url=API_BASE, timeout=60.0) as client:
        phases = await client.get("/lifecycle/phases")
        phases.raise_for_status()
        assert len(phases.json()["artifact_types"]) == 6
        print(f"[1/8] MVP phases: {phases.json()['phases'][-3:]}...")

        slug = f"support-portal-{uuid.uuid4().hex[:8]}"
        app_resp = await client.post(
            "/applications",
            json={"slug": slug, "name": "Support Portal", "owners": {"product": "demo"}},
        )
        app_resp.raise_for_status()
        app_id = app_resp.json()["id"]
        print(f"[2/8] created application: {app_id}")

        patch_resp = await client.patch(
            f"/applications/{app_id}",
            json={"description": "Sprint 1 lifecycle core demo"},
        )
        patch_resp.raise_for_status()
        print(f"[3/8] updated application description")

        run_resp = await client.post(
            f"/applications/{app_id}/lifecycle-runs",
            json={"input_text": DEMO_INPUT, "workflow_name": "mvp_requirement_to_backlog"},
        )
        run_resp.raise_for_status()
        run = run_resp.json()
        run_id = run["id"]
        print(f"[4/8] lifecycle run: {run_id} status={run['status']}")

        detail = (await client.get(f"/lifecycle-runs/{run_id}")).json()
        artifact_types = {a["artifact_type"] for a in detail["artifacts"]}
        assert artifact_types == EXPECTED_ARTIFACTS, f"artifacts mismatch: {artifact_types}"
        assert len(detail["agent_runs"]) == 6
        assert len(detail["transitions"]) >= 6
        print(
            f"[5/8] run detail: agents={len(detail['agent_runs'])} "
            f"artifacts={len(detail['artifacts'])} transitions={len(detail['transitions'])}"
        )

        app_detail = (await client.get(f"/applications/{app_id}")).json()
        assert app_detail["lifecycle_record"]["current_phase"] == "approved_backlog"
        print(f"[6/8] application phase: {app_detail['lifecycle_record']['current_phase']}")

        for artifact in detail["artifacts"]:
            art = (await client.get(f"/artifacts/{artifact['id']}")).json()
            assert art.get("content"), f"missing content for {artifact['artifact_type']}"
            assert art.get("metadata"), f"missing metadata for {artifact['artifact_type']}"
        print("[7/8] artifact viewer: all six artifacts readable with content + metadata")

        approval_id = detail["approvals"][0]["id"]
        await client.post(
            f"/approvals/{approval_id}/approve",
            json={"reason": "Sprint 1 demo", "decided_by": "reviewer"},
        )
        print(f"[8/8] approved: {approval_id}")
        print("Sprint 1 E2E demo completed successfully.")


if __name__ == "__main__":
    try:
        asyncio.run(run_demo())
    except httpx.HTTPError as exc:
        print(f"E2E demo failed: {exc}", file=sys.stderr)
        sys.exit(1)

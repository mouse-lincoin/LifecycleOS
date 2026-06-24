#!/usr/bin/env python3
"""Sprint 3 E2E: R0/R1 auto, R3 approval+execute, R4 blocked, lifecycle approval + issue."""

from __future__ import annotations

import asyncio
import sys
import uuid

import httpx

API = "http://localhost:8000"


async def main() -> None:
    async with httpx.AsyncClient(base_url=API, timeout=60.0) as client:
        slug = f"sprint3-{uuid.uuid4().hex[:8]}"
        app_id = (
            await client.post("/applications", json={"slug": slug, "name": "Sprint3 Tool GW"})
        ).json()["id"]
        print(f"[1/7] application: {app_id}")

        r0 = (
            await client.post(
                "/tool-requests",
                json={
                    "application_id": app_id,
                    "tool_name": "docs_reader",
                    "action": "search_docs",
                    "input_params": {"query_or_uri": "lifecycle spec"},
                },
            )
        ).json()
        assert r0["status"] == "succeeded" and r0["risk_level"] == "R0"
        print(f"[2/7] R0 auto-executed: {r0['result_ref']}")

        r3 = (
            await client.post(
                "/tool-requests",
                json={
                    "application_id": app_id,
                    "tool_name": "ci_deployer",
                    "action": "trigger_staging_deploy",
                    "input_params": {"application_id": str(app_id), "environment": "staging"},
                },
            )
        ).json()
        assert r3["status"] == "waiting_approval" and r3["requires_approval"]
        assert r3["approval_id"]
        print(f"[3/7] R3 waiting approval: {r3['approval_id']}")

        approved_r3 = (
            await client.post(
                f"/approvals/{r3['approval_id']}/approve",
                json={"reason": "staging ok", "decided_by": "sre"},
            )
        ).json()
        assert approved_r3["status"] == "approved"
        r3_after = (await client.get(f"/tool-requests/{r3['id']}")).json()
        assert r3_after["status"] == "succeeded"
        print(f"[4/7] R3 executed after approval: {r3_after['result_ref']}")

        r4 = (
            await client.post(
                "/tool-requests",
                json={
                    "application_id": app_id,
                    "tool_name": "production_ops",
                    "action": "production_deploy",
                    "input_params": {"application_id": str(app_id), "service": "api"},
                },
            )
        ).json()
        assert r4["status"] == "waiting_approval"
        await client.post(
            f"/approvals/{r4['approval_id']}/approve",
            json={"reason": "attempt prod", "decided_by": "ops"},
        )
        r4_after = (await client.get(f"/tool-requests/{r4['id']}")).json()
        assert r4_after["status"] == "failed"
        assert "R4" in (r4_after.get("error_message") or "")
        print(f"[5/7] R4 blocked after approval: {r4_after['error_message']}")

        run = (
            await client.post(
                f"/applications/{app_id}/lifecycle-runs",
                json={"input_text": "客户支持门户 MVP"},
            )
        ).json()
        assert run["status"] == "waiting_approval"
        approval_id = (await client.get(f"/lifecycle-runs/{run['id']}")).json()["approvals"][0]["id"]

        detail_before = (await client.get(f"/approvals/{approval_id}")).json()
        assert detail_before["lifecycle_run_status"] == "waiting_approval"
        print(f"[6/7] lifecycle approval detail ok: {approval_id}")

        await client.post(
            f"/approvals/{approval_id}/approve",
            json={"reason": "package ready", "decided_by": "product-owner"},
        )
        run_after = (await client.get(f"/lifecycle-runs/{run['id']}")).json()
        assert run_after["status"] == "succeeded"
        tools = (await client.get("/tool-requests", params={"lifecycle_run_id": run["id"]})).json()["items"]
        issue_tools = [t for t in tools if t["tool_name"] == "issue_creator"]
        assert issue_tools and issue_tools[0]["status"] == "succeeded"
        print(f"[7/7] lifecycle approved → issue created: {issue_tools[0]['result_ref']}")

    print("Sprint 3 E2E completed successfully.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except httpx.HTTPError as exc:
        print(f"Sprint 3 E2E failed: {exc}", file=sys.stderr)
        sys.exit(1)

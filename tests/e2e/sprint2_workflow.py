#!/usr/bin/env python3
"""Sprint 2 E2E: agent registry, schema-valid workflow, failure stop."""

from __future__ import annotations

import asyncio
import sys
import uuid

import httpx

FORCE_FAIL_MARKER = "__FORCE_AGENT_FAIL__"

API_BASE = "http://localhost:8000"
DEMO_INPUT = "我们希望做一个客户支持门户，帮助企业客户自助查询工单和知识库。"
EXPECTED_AGENTS = {
    "prd_agent",
    "architecture_agent",
    "engineering_agent",
    "qa_agent",
    "release_agent",
    "review_agent",
}


async def run_success_path(client: httpx.AsyncClient) -> None:
    agents = (await client.get("/agents")).json()["items"]
    assert {a["name"] for a in agents} == EXPECTED_AGENTS
    print(f"[success 1/5] agent registry: {len(agents)} agents")

    slug = f"sprint2-{uuid.uuid4().hex[:8]}"
    app_id = (
        await client.post("/applications", json={"slug": slug, "name": "Sprint2 App"})
    ).json()["id"]
    print(f"[success 2/5] application: {app_id}")

    run = (
        await client.post(
            f"/applications/{app_id}/lifecycle-runs",
            json={"input_text": DEMO_INPUT},
        )
    ).json()
    assert run["status"] == "waiting_approval"
    print(f"[success 3/5] lifecycle run: {run['id']} status={run['status']}")

    detail = (await client.get(f"/lifecycle-runs/{run['id']}")).json()
    assert len(detail["agent_runs"]) == 6
    assert len(detail["artifacts"]) == 6
    assert all(ar["status"] == "succeeded" for ar in detail["agent_runs"])
    print(f"[success 4/5] six agent_runs + six artifacts")

    art = (await client.get(f"/artifacts/{detail['artifacts'][0]['id']}")).json()
    assert art["metadata"].get("structured_output")
    print("[success 5/5] artifact has structured_output metadata")


async def run_failure_path(client: httpx.AsyncClient) -> None:
    slug = f"sprint2-fail-{uuid.uuid4().hex[:8]}"
    app_id = (
        await client.post("/applications", json={"slug": slug, "name": "Fail App"})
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
    print(f"[failure] run stopped at first agent, artifacts={len(detail['artifacts'])}")


async def main() -> None:
    async with httpx.AsyncClient(base_url=API_BASE, timeout=60.0) as client:
        await run_success_path(client)
        await run_failure_path(client)
    print("Sprint 2 E2E completed successfully.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except httpx.HTTPError as exc:
        print(f"Sprint 2 E2E failed: {exc}", file=sys.stderr)
        sys.exit(1)

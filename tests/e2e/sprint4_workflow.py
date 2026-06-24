#!/usr/bin/env python3
"""Sprint 4 E2E: eval scoring, readiness, risk blocking on lifecycle approval."""

from __future__ import annotations

import asyncio
import sys
import uuid

import httpx

API = "http://localhost:8000"

METRICS = [
    "prd_completeness",
    "architecture_executability",
    "qa_coverage",
    "release_readiness",
]


async def main() -> None:
    async with httpx.AsyncClient(base_url=API, timeout=120.0) as client:
        slug = f"sprint4-{uuid.uuid4().hex[:8]}"
        app_id = (
            await client.post("/applications", json={"slug": slug, "name": "Sprint4 Eval Risk"})
        ).json()["id"]
        print(f"[1/6] application: {app_id}")

        run = (
            await client.post(
                f"/applications/{app_id}/lifecycle-runs",
                json={"input_text": "客户门户 MVP"},
            )
        ).json()
        run_id = run["id"]
        assert run["status"] == "waiting_approval"
        print(f"[2/6] lifecycle run waiting approval: {run_id}")

        for i, metric in enumerate(METRICS):
            res = await client.post(
                f"/lifecycle-runs/{run_id}/evals",
                json={"metric_name": metric, "score": 0.7 + i * 0.05, "evaluator": "e2e"},
            )
            assert res.status_code == 201, res.text

        readiness = (await client.get(f"/lifecycle-runs/{run_id}/readiness")).json()
        assert readiness["complete"] is True
        assert readiness["readiness_score"] is not None
        print(f"[3/6] readiness score: {readiness['readiness_score']}")

        detail = (await client.get(f"/lifecycle-runs/{run_id}")).json()
        assert detail["readiness_score"] == readiness["readiness_score"]
        assert len(detail["eval_results"]) == 4
        print("[4/6] lifecycle run detail includes eval_results")

        approval_id = detail["approvals"][0]["id"]
        approved = (
            await client.post(
                f"/approvals/{approval_id}/approve",
                json={"reason": "scores ok", "decided_by": "e2e"},
            )
        ).json()
        assert approved["status"] == "approved"
        run_after = (await client.get(f"/lifecycle-runs/{run_id}")).json()
        assert run_after["status"] == "succeeded"
        print("[5/6] lifecycle approved after eval scoring")

        slug_block = f"sprint4-block-{uuid.uuid4().hex[:8]}"
        app_block = (
            await client.post("/applications", json={"slug": slug_block, "name": "Sprint4 Block"})
        ).json()["id"]
        run_block = (
            await client.post(
                f"/applications/{app_block}/lifecycle-runs",
                json={"input_text": "__HIGH_RISK__ customer portal"},
            )
        ).json()
        block_detail = (await client.get(f"/lifecycle-runs/{run_block['id']}")).json()
        blocking = (
            await client.get(
                f"/applications/{app_block}/risks/blocking",
                params={"lifecycle_run_id": run_block["id"]},
            )
        ).json()
        assert blocking["blocks_approval"] is True
        assert blocking["blocking_count"] >= 1

        block_approval_id = block_detail["approvals"][0]["id"]
        block_res = await client.post(
            f"/approvals/{block_approval_id}/approve",
            json={"reason": "try approve", "decided_by": "e2e"},
        )
        assert block_res.status_code == 409
        assert "blocked" in block_res.json()["detail"].lower()
        print(f"[6/6] high risk blocks approval: {block_res.json()['detail']}")

    print("Sprint 4 E2E completed successfully.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except httpx.HTTPError as exc:
        print(f"Sprint 4 E2E failed: {exc}", file=sys.stderr)
        sys.exit(1)

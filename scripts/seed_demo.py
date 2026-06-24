#!/usr/bin/env python3
"""Idempotent pilot demo seed via LifecycleOS API."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests" / "e2e"))

from fixtures.demo_data import (  # noqa: E402
    API_BASE,
    DEMO_DESCRIPTION,
    DEMO_INPUT,
    DEMO_NAME,
    DEMO_OWNERS,
    DEMO_SLUG,
    DEMO_WORKFLOW,
)


async def seed(*, start_run: bool = False, api_base: str = API_BASE) -> dict:
    async with httpx.AsyncClient(base_url=api_base, timeout=60.0) as client:
        health = await client.get("/health")
        health.raise_for_status()

        apps = (await client.get("/applications")).json()["items"]
        existing = next((a for a in apps if a["slug"] == DEMO_SLUG), None)

        if existing:
            application = existing
            created = False
            print(f"demo application already exists: {application['id']} ({DEMO_SLUG})")
        else:
            resp = await client.post(
                "/applications",
                json={
                    "slug": DEMO_SLUG,
                    "name": DEMO_NAME,
                    "description": DEMO_DESCRIPTION,
                    "owners": DEMO_OWNERS,
                },
            )
            resp.raise_for_status()
            application = resp.json()
            created = True
            print(f"created demo application: {application['id']} ({DEMO_SLUG})")

        result: dict = {
            "application_id": application["id"],
            "slug": DEMO_SLUG,
            "created": created,
            "lifecycle_run_id": None,
            "approval_id": None,
            "status": application.get("status"),
        }

        if start_run:
            run_resp = await client.post(
                f"/applications/{application['id']}/lifecycle-runs",
                json={
                    "input_text": DEMO_INPUT,
                    "input_refs": [],
                    "workflow_name": DEMO_WORKFLOW,
                },
            )
            run_resp.raise_for_status()
            run = run_resp.json()
            result["lifecycle_run_id"] = run["id"]
            result["status"] = run["status"]

            detail = (await client.get(f"/lifecycle-runs/{run['id']}")).json()
            if detail.get("approvals"):
                result["approval_id"] = detail["approvals"][0]["id"]

            print(
                f"started lifecycle run: {run['id']} status={run['status']} "
                f"artifacts={len(detail.get('artifacts', []))}"
            )

        print("Pilot console URLs:")
        print("  - http://localhost:3000/risks")
        print("  - http://localhost:3000/review" + (
            f"?run_id={result['lifecycle_run_id']}" if result["lifecycle_run_id"] else ""
        ))
        print("  - http://localhost:3000/approvals")
        return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed LifecycleOS pilot demo application")
    parser.add_argument("--start-run", action="store_true", help="Start a lifecycle run after seeding")
    parser.add_argument("--api-base", default=API_BASE, help="Lifecycle API base URL")
    args = parser.parse_args()

    try:
        asyncio.run(seed(start_run=args.start_run, api_base=args.api_base))
    except httpx.HTTPError as exc:
        print(f"seed failed: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

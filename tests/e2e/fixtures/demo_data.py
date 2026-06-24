"""Shared deterministic demo data for seed scripts and E2E workflows."""

from __future__ import annotations

DEMO_SLUG = "demo-customer-support-portal"
DEMO_NAME = "Customer Support Portal"
DEMO_DESCRIPTION = "LifecycleOS pilot demo application for internal onboarding."
DEMO_OWNERS = {"product": "pilot-user", "engineering": "pilot-lead"}
DEMO_INPUT = "我们希望做一个客户支持门户，帮助企业客户自助查询工单和知识库。"
DEMO_WORKFLOW = "mvp_requirement_to_backlog"

FORCE_FAIL_MARKER = "__FORCE_AGENT_FAIL__"
HIGH_RISK_MARKER = "__HIGH_RISK__"

EXPECTED_AGENT_NAMES = frozenset(
    {
        "prd_agent",
        "architecture_agent",
        "engineering_agent",
        "qa_agent",
        "release_agent",
        "review_agent",
    }
)

EXPECTED_ARTIFACT_COUNT = 6
API_BASE = "http://localhost:8000"

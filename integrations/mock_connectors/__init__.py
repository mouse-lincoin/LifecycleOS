from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass
class ConnectorResult:
    success: bool
    result_ref: str | None = None
    payload: dict[str, Any] | None = None
    error: str | None = None


class Connector(Protocol):
    name: str

    async def execute(self, action: str, params: dict[str, Any]) -> ConnectorResult: ...


class MockDocsReaderConnector:
    name = "docs_reader"

    async def execute(self, action: str, params: dict[str, Any]) -> ConnectorResult:
        if action not in {"read_doc", "search_docs"}:
            return ConnectorResult(success=False, error=f"unsupported action: {action}")
        query = params.get("query_or_uri", "")
        return ConnectorResult(
            success=True,
            result_ref=f"mock://docs/{action}",
            payload={
                "matches": [
                    {
                        "title": "MVP Implementation Spec",
                        "uri": "docs/agentic_application_lifecycle_mvp_implementation_spec.md",
                        "snippet": f"Mock search hit for: {query}",
                    }
                ]
            },
        )


class MockGitReaderConnector:
    name = "git_reader"

    async def execute(self, action: str, params: dict[str, Any]) -> ConnectorResult:
        if action not in {"read_repo_tree", "read_file", "search_code"}:
            return ConnectorResult(success=False, error=f"unsupported action: {action}")
        repo = params.get("repo", "lifecycle-os")
        ref = params.get("ref", "main")
        return ConnectorResult(
            success=True,
            result_ref=f"mock://git/{repo}@{ref}/{action}",
            payload={"files": ["README.md", "services/lifecycle-api/app/main.py"]},
        )


class MockArtifactWriterConnector:
    name = "artifact_writer"

    async def execute(self, action: str, params: dict[str, Any]) -> ConnectorResult:
        if action not in {"write_artifact", "update_artifact_status"}:
            return ConnectorResult(success=False, error=f"unsupported action: {action}")
        app_id = params.get("application_id", "unknown")
        artifact_type = params.get("artifact_type", "prd")
        return ConnectorResult(
            success=True,
            result_ref=f"file://artifacts/{app_id}/{artifact_type}/v1/content.md",
            payload={"written": True, "bytes": len(params.get("content", ""))},
        )


class MockIssueCreatorConnector:
    name = "issue_creator"

    async def execute(self, action: str, params: dict[str, Any]) -> ConnectorResult:
        if action not in {"create_issue", "create_epic"}:
            return ConnectorResult(success=False, error=f"unsupported action: {action}")
        return ConnectorResult(
            success=True,
            result_ref="mock://issues/ALM-1001",
            payload={
                "issue_key": "ALM-1001",
                "title": params.get("title", "Backlog item"),
                "url": "https://issues.example.com/ALM-1001",
            },
        )


class MockApprovalRequesterConnector:
    name = "approval_requester"

    async def execute(self, action: str, params: dict[str, Any]) -> ConnectorResult:
        if action != "create_approval":
            return ConnectorResult(success=False, error=f"unsupported action: {action}")
        return ConnectorResult(
            success=True,
            result_ref="mock://approvals/pending",
            payload={"approval_type": params.get("approval_type", "lifecycle_review")},
        )


class MockCiDeployerConnector:
    name = "ci_deployer"

    async def execute(self, action: str, params: dict[str, Any]) -> ConnectorResult:
        if action != "trigger_staging_deploy":
            return ConnectorResult(success=False, error=f"unsupported action: {action}")
        return ConnectorResult(
            success=True,
            result_ref=f"mock://deploy/staging/{params.get('application_id')}",
            payload={"environment": params.get("environment", "staging"), "status": "triggered"},
        )


class MockProductionOpsConnector:
    name = "production_ops"

    async def execute(self, action: str, params: dict[str, Any]) -> ConnectorResult:
        if action != "production_deploy":
            return ConnectorResult(success=False, error=f"unsupported action: {action}")
        return ConnectorResult(
            success=True,
            result_ref=f"mock://deploy/production/{params.get('service')}",
            payload={"service": params.get("service"), "status": "would_deploy"},
        )


CONNECTOR_REGISTRY: dict[str, Connector] = {
    "docs_reader": MockDocsReaderConnector(),
    "git_reader": MockGitReaderConnector(),
    "artifact_writer": MockArtifactWriterConnector(),
    "issue_creator": MockIssueCreatorConnector(),
    "approval_requester": MockApprovalRequesterConnector(),
    "ci_deployer": MockCiDeployerConnector(),
    "production_ops": MockProductionOpsConnector(),
}

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class DocsReaderParams(BaseModel):
    query_or_uri: str


class GitReaderParams(BaseModel):
    repo: str
    ref: str = "main"


class ArtifactWriterParams(BaseModel):
    application_id: str
    artifact_type: str
    content: str


class IssueCreatorParams(BaseModel):
    project_key: str
    title: str
    body: str


class ApprovalRequesterParams(BaseModel):
    application_id: str
    subject_type: str
    subject_id: str
    approval_type: str


class CiDeployerParams(BaseModel):
    application_id: str
    environment: str


class ProductionOpsParams(BaseModel):
    application_id: str
    service: str


ACTION_SCHEMAS: dict[tuple[str, str], type[BaseModel]] = {
    ("docs_reader", "read_doc"): DocsReaderParams,
    ("docs_reader", "search_docs"): DocsReaderParams,
    ("git_reader", "read_repo_tree"): GitReaderParams,
    ("git_reader", "read_file"): GitReaderParams,
    ("git_reader", "search_code"): GitReaderParams,
    ("artifact_writer", "write_artifact"): ArtifactWriterParams,
    ("artifact_writer", "update_artifact_status"): ArtifactWriterParams,
    ("issue_creator", "create_issue"): IssueCreatorParams,
    ("issue_creator", "create_epic"): IssueCreatorParams,
    ("approval_requester", "create_approval"): ApprovalRequesterParams,
    ("ci_deployer", "trigger_staging_deploy"): CiDeployerParams,
    ("production_ops", "production_deploy"): ProductionOpsParams,
}


def validate_tool_params(tool_name: str, action: str, params: dict[str, Any]) -> list[str]:
    schema = ACTION_SCHEMAS.get((tool_name, action))
    if schema is None:
        return [f"no schema registered for {tool_name}.{action}"]
    try:
        schema.model_validate(params)
        return []
    except Exception as exc:
        return [str(exc)]

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CreateApplicationRequest(BaseModel):
    slug: str
    name: str
    description: str | None = None
    owners: dict[str, Any] = Field(default_factory=dict)


class UpdateApplicationRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    owners: dict[str, Any] | None = None
    status: str | None = None


class AgentInfo(BaseModel):
    name: str
    lifecycle_phase: str
    purpose: str
    inputs: list[str]
    output_artifact_type: str
    quality_gate: list[str]
    contract_version: str
    system_prompt_preview: str


class Application(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    slug: str
    name: str
    description: str | None = None
    status: str
    owners: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


class LifecycleRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    current_phase: str
    status: str
    phase_index: int | None = None
    context: dict[str, Any] = Field(default_factory=dict)


class ApplicationDetail(Application):
    lifecycle_record: LifecycleRecord | None = None
    latest_artifacts: list["Artifact"] = Field(default_factory=list)


class StartLifecycleRunRequest(BaseModel):
    input_text: str
    input_refs: list[str] = Field(default_factory=list)
    workflow_name: str = "mvp_requirement_to_backlog"


class LifecycleRun(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    application_id: UUID
    workflow_name: str
    status: str
    current_step: str | None = None
    trace_id: str | None = None
    error_message: str | None = None
    created_at: datetime


class AgentRun(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    agent_name: str
    status: str
    model: str | None = None
    trace_id: str | None = None
    output_summary: str | None = None


class Artifact(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    artifact_type: str
    version: int
    title: str
    status: str
    storage_uri: str
    summary: str | None = None


class ArtifactDetail(Artifact):
    metadata: dict[str, Any] = Field(default_factory=dict)
    content: str | None = None


class ToolRequestCreate(BaseModel):
    application_id: UUID
    lifecycle_run_id: UUID | None = None
    agent_run_id: UUID | None = None
    tool_name: str
    action: str
    input_params: dict[str, Any] = Field(default_factory=dict)


class ToolRequestResponse(BaseModel):
    id: UUID
    application_id: UUID
    tool_name: str
    action: str
    risk_level: str
    status: str
    requires_approval: bool
    result_ref: str | None = None
    error_message: str | None = None
    approval_id: UUID | None = None
    lifecycle_run_id: UUID | None = None


class Approval(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    approval_type: str
    risk_level: str
    subject_type: str
    subject_id: UUID | None = None
    status: str
    requested_at: datetime
    decided_at: datetime | None = None


class ApprovalDetail(Approval):
    application_id: UUID
    lifecycle_run_id: UUID | None = None
    requested_by: str | None = None
    approver: str | None = None
    decision_reason: str | None = None
    request_payload: dict[str, Any] = Field(default_factory=dict)
    linked_tool_request: ToolRequestResponse | None = None
    lifecycle_run_status: str | None = None


class DecisionRequest(BaseModel):
    reason: str | None = None
    decided_by: str | None = None


class Risk(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    severity: str
    risk_type: str
    title: str
    description: str
    mitigation: str | None = None
    status: str


class TraceSummary(BaseModel):
    trace_id: str
    lifecycle_run_id: UUID
    spans: list[dict[str, Any]] = Field(default_factory=list)


class LifecycleTransition(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    from_phase: str | None = None
    to_phase: str
    gate_name: str
    gate_result: dict[str, Any] = Field(default_factory=dict)
    status: str
    created_at: datetime


class SubmitEvalRequest(BaseModel):
    metric_name: str
    score: float = Field(ge=0.0, le=1.0)
    notes: str | None = None
    evaluator: str | None = None


class EvalResultResponse(BaseModel):
    id: UUID
    metric_name: str
    score: float | None = None
    notes: str | None = None
    evaluator: str
    created_at: datetime


class ReadinessSummary(BaseModel):
    run_id: UUID
    readiness_score: float | None = None
    metrics_scored: int
    metrics_required: int
    complete: bool
    evals: list[EvalResultResponse] = Field(default_factory=list)


class RiskBlockingSummary(BaseModel):
    application_id: UUID
    lifecycle_run_id: UUID | None = None
    blocking_count: int
    blocks_approval: bool
    risks: list[Risk] = Field(default_factory=list)


class LifecycleRunDetail(LifecycleRun):
    agent_runs: list[AgentRun] = Field(default_factory=list)
    artifacts: list[Artifact] = Field(default_factory=list)
    risks: list[Risk] = Field(default_factory=list)
    approvals: list[Approval] = Field(default_factory=list)
    transitions: list[LifecycleTransition] = Field(default_factory=list)
    readiness_score: float | None = None
    eval_results: list[EvalResultResponse] = Field(default_factory=list)


class ItemsResponse(BaseModel):
    items: list[Any]

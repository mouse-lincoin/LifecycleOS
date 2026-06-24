import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.types import (
    app_status_enum,
    approval_status_enum,
    artifact_status_enum,
    lifecycle_phase_enum,
    risk_severity_enum,
    risk_status_enum,
    run_status_enum,
    tool_risk_level_enum,
)


class AppStatus(str, enum.Enum):
    draft = "draft"
    active = "active"
    paused = "paused"
    retired = "retired"


class LifecyclePhase(str, enum.Enum):
    idea = "idea"
    requirement = "requirement"
    product_design = "product_design"
    technical_design = "technical_design"
    development_planning = "development_planning"
    testing_planning = "testing_planning"
    release_planning = "release_planning"
    approved_backlog = "approved_backlog"
    development = "development"
    testing = "testing"
    release = "release"
    operate = "operate"
    iterate = "iterate"
    retire = "retire"


class RunStatus(str, enum.Enum):
    queued = "queued"
    running = "running"
    waiting_approval = "waiting_approval"
    succeeded = "succeeded"
    failed = "failed"
    cancelled = "cancelled"


class ArtifactStatus(str, enum.Enum):
    draft = "draft"
    in_review = "in_review"
    approved = "approved"
    superseded = "superseded"
    rejected = "rejected"


class RiskSeverity(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class RiskStatus(str, enum.Enum):
    open = "open"
    mitigating = "mitigating"
    accepted = "accepted"
    resolved = "resolved"
    rejected = "rejected"


class ApprovalStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    cancelled = "cancelled"
    expired = "expired"


class ToolRiskLevel(str, enum.Enum):
    R0 = "R0"
    R1 = "R1"
    R2 = "R2"
    R3 = "R3"
    R4 = "R4"


class Application(Base):
    __tablename__ = "applications"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[AppStatus] = mapped_column(app_status_enum, nullable=False, default=AppStatus.draft)
    owners: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    metadata_: Mapped[dict] = mapped_column("metadata", JSONB, nullable=False, server_default="{}")
    created_by: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    lifecycle_record: Mapped["LifecycleRecord | None"] = relationship(back_populates="application", uselist=False)
    lifecycle_runs: Mapped[list["LifecycleRun"]] = relationship(back_populates="application")


class LifecycleRecord(Base):
    __tablename__ = "lifecycle_records"
    __table_args__ = (UniqueConstraint("application_id"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"))
    current_phase: Mapped[LifecyclePhase] = mapped_column(lifecycle_phase_enum, nullable=False, default=LifecyclePhase.idea)
    status: Mapped[RunStatus] = mapped_column(run_status_enum, nullable=False, default=RunStatus.queued)
    phase_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    context: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    application: Mapped[Application] = relationship(back_populates="lifecycle_record")


class LifecycleRun(Base):
    __tablename__ = "lifecycle_runs"
    __table_args__ = (Index("idx_lifecycle_runs_app_status", "application_id", "status", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"))
    workflow_name: Mapped[str] = mapped_column(Text, nullable=False, default="mvp_requirement_to_backlog")
    trigger_type: Mapped[str] = mapped_column(Text, nullable=False, default="user_request")
    input_text: Mapped[str | None] = mapped_column(Text)
    input_refs: Mapped[list] = mapped_column(JSONB, nullable=False, server_default="[]")
    requested_by: Mapped[str | None] = mapped_column(Text)
    status: Mapped[RunStatus] = mapped_column(run_status_enum, nullable=False, default=RunStatus.queued)
    current_step: Mapped[str | None] = mapped_column(Text)
    phase_from: Mapped[LifecyclePhase | None] = mapped_column(lifecycle_phase_enum)
    phase_to: Mapped[LifecyclePhase | None] = mapped_column(lifecycle_phase_enum)
    trace_id: Mapped[str | None] = mapped_column(Text)
    error_message: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    application: Mapped[Application] = relationship(back_populates="lifecycle_runs")
    agent_runs: Mapped[list["AgentRun"]] = relationship(back_populates="lifecycle_run")
    artifacts: Mapped[list["Artifact"]] = relationship(back_populates="lifecycle_run")


class LifecycleTransition(Base):
    __tablename__ = "lifecycle_transitions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lifecycle_run_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("lifecycle_runs.id", ondelete="SET NULL"))
    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"))
    from_phase: Mapped[LifecyclePhase | None] = mapped_column(lifecycle_phase_enum)
    to_phase: Mapped[LifecyclePhase] = mapped_column(lifecycle_phase_enum, nullable=False)
    gate_name: Mapped[str] = mapped_column(Text, nullable=False)
    gate_result: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    status: Mapped[RunStatus] = mapped_column(run_status_enum, nullable=False, default=RunStatus.queued)
    created_by: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AgentRun(Base):
    __tablename__ = "agent_runs"
    __table_args__ = (Index("idx_agent_runs_lifecycle_run", "lifecycle_run_id", "agent_name"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    lifecycle_run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("lifecycle_runs.id", ondelete="CASCADE"))
    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"))
    agent_name: Mapped[str] = mapped_column(Text, nullable=False)
    agent_version: Mapped[str] = mapped_column(Text, nullable=False, default="0.1")
    role: Mapped[str | None] = mapped_column(Text)
    status: Mapped[RunStatus] = mapped_column(run_status_enum, nullable=False, default=RunStatus.queued)
    model: Mapped[str | None] = mapped_column(Text)
    trace_id: Mapped[str | None] = mapped_column(Text)
    input_hash: Mapped[str | None] = mapped_column(Text)
    prompt_version: Mapped[str | None] = mapped_column(Text)
    output_summary: Mapped[str | None] = mapped_column(Text)
    raw_output_ref: Mapped[str | None] = mapped_column(Text)
    token_input: Mapped[int | None] = mapped_column(Integer, default=0)
    token_output: Mapped[int | None] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float | None] = mapped_column(Numeric(12, 6), default=0)
    error_message: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    lifecycle_run: Mapped[LifecycleRun] = relationship(back_populates="agent_runs")


class Artifact(Base):
    __tablename__ = "artifacts"
    __table_args__ = (
        UniqueConstraint("application_id", "artifact_type", "version"),
        Index("idx_artifacts_app_type", "application_id", "artifact_type", "version"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"))
    lifecycle_run_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("lifecycle_runs.id", ondelete="SET NULL"))
    agent_run_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("agent_runs.id", ondelete="SET NULL"))
    artifact_type: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[ArtifactStatus] = mapped_column(artifact_status_enum, nullable=False, default=ArtifactStatus.draft)
    mime_type: Mapped[str] = mapped_column(Text, nullable=False, default="text/markdown")
    storage_uri: Mapped[str] = mapped_column(Text, nullable=False)
    checksum_sha256: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    metadata_: Mapped[dict] = mapped_column("metadata", JSONB, nullable=False, server_default="{}")
    created_by: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    lifecycle_run: Mapped[LifecycleRun | None] = relationship(back_populates="artifacts")


class Risk(Base):
    __tablename__ = "risks"
    __table_args__ = (Index("idx_risks_app_status", "application_id", "status", "severity"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"))
    lifecycle_run_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("lifecycle_runs.id", ondelete="SET NULL"))
    source_agent_run_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("agent_runs.id", ondelete="SET NULL"))
    severity: Mapped[RiskSeverity] = mapped_column(risk_severity_enum, nullable=False)
    risk_type: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    mitigation: Mapped[str | None] = mapped_column(Text)
    owner: Mapped[str | None] = mapped_column(Text)
    status: Mapped[RiskStatus] = mapped_column(risk_status_enum, nullable=False, default=RiskStatus.open)
    accepted_by: Mapped[str | None] = mapped_column(Text)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Approval(Base):
    __tablename__ = "approvals"
    __table_args__ = (Index("idx_approvals_status", "status", "requested_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"))
    lifecycle_run_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("lifecycle_runs.id", ondelete="SET NULL"))
    approval_type: Mapped[str] = mapped_column(Text, nullable=False)
    risk_level: Mapped[ToolRiskLevel] = mapped_column(tool_risk_level_enum, nullable=False, default=ToolRiskLevel.R2)
    subject_type: Mapped[str] = mapped_column(Text, nullable=False)
    subject_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    requested_by: Mapped[str | None] = mapped_column(Text)
    approver: Mapped[str | None] = mapped_column(Text)
    status: Mapped[ApprovalStatus] = mapped_column(approval_status_enum, nullable=False, default=ApprovalStatus.pending)
    request_payload: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    decision_reason: Mapped[str | None] = mapped_column(Text)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ToolRequest(Base):
    __tablename__ = "tool_requests"
    __table_args__ = (Index("idx_tool_requests_run", "lifecycle_run_id", "risk_level", "status"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"))
    lifecycle_run_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("lifecycle_runs.id", ondelete="SET NULL"))
    agent_run_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("agent_runs.id", ondelete="SET NULL"))
    tool_name: Mapped[str] = mapped_column(Text, nullable=False)
    action: Mapped[str] = mapped_column(Text, nullable=False)
    risk_level: Mapped[ToolRiskLevel] = mapped_column(tool_risk_level_enum, nullable=False)
    status: Mapped[RunStatus] = mapped_column(run_status_enum, nullable=False, default=RunStatus.queued)
    requires_approval: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    approval_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("approvals.id", ondelete="SET NULL"))
    input_params: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    result_ref: Mapped[str | None] = mapped_column(Text)
    error_message: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EvalResult(Base):
    __tablename__ = "eval_results"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("applications.id", ondelete="CASCADE"))
    lifecycle_run_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("lifecycle_runs.id", ondelete="SET NULL"))
    agent_run_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("agent_runs.id", ondelete="SET NULL"))
    artifact_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("artifacts.id", ondelete="SET NULL"))
    eval_type: Mapped[str] = mapped_column(Text, nullable=False)
    metric_name: Mapped[str] = mapped_column(Text, nullable=False)
    score: Mapped[float | None] = mapped_column(Numeric(5, 2))
    passed: Mapped[bool | None] = mapped_column(Boolean)
    evaluator: Mapped[str] = mapped_column(Text, nullable=False, default="human")
    details: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (Index("idx_audit_events_subject", "subject_type", "subject_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("applications.id", ondelete="SET NULL"))
    actor_type: Mapped[str] = mapped_column(Text, nullable=False)
    actor_id: Mapped[str | None] = mapped_column(Text)
    event_type: Mapped[str] = mapped_column(Text, nullable=False)
    subject_type: Mapped[str | None] = mapped_column(Text)
    subject_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    event: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

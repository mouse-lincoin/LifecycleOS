from sqlalchemy.dialects.postgresql import ENUM

app_status_enum = ENUM(
    "draft", "active", "paused", "retired", name="app_status", create_type=False
)
lifecycle_phase_enum = ENUM(
    "idea",
    "requirement",
    "product_design",
    "technical_design",
    "development_planning",
    "testing_planning",
    "release_planning",
    "approved_backlog",
    "development",
    "testing",
    "release",
    "operate",
    "iterate",
    "retire",
    name="lifecycle_phase",
    create_type=False,
)
run_status_enum = ENUM(
    "queued",
    "running",
    "waiting_approval",
    "succeeded",
    "failed",
    "cancelled",
    name="run_status",
    create_type=False,
)
artifact_status_enum = ENUM(
    "draft", "in_review", "approved", "superseded", "rejected",
    name="artifact_status",
    create_type=False,
)
risk_severity_enum = ENUM(
    "low", "medium", "high", "critical", name="risk_severity", create_type=False
)
risk_status_enum = ENUM(
    "open", "mitigating", "accepted", "resolved", "rejected",
    name="risk_status",
    create_type=False,
)
approval_status_enum = ENUM(
    "pending", "approved", "rejected", "cancelled", "expired",
    name="approval_status",
    create_type=False,
)
tool_risk_level_enum = ENUM(
    "R0", "R1", "R2", "R3", "R4", name="tool_risk_level", create_type=False
)

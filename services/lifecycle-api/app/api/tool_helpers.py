from uuid import UUID

from app.models import ToolRequest
from app.schemas import ToolRequestResponse


def tool_request_response(tr: ToolRequest) -> ToolRequestResponse:
    risk_level = tr.risk_level.value if hasattr(tr.risk_level, "value") else tr.risk_level
    status = tr.status.value if hasattr(tr.status, "value") else tr.status
    return ToolRequestResponse(
        id=tr.id,
        application_id=tr.application_id,
        tool_name=tr.tool_name,
        action=tr.action,
        risk_level=risk_level,
        status=status,
        requires_approval=tr.requires_approval,
        result_ref=tr.result_ref,
        error_message=tr.error_message,
        approval_id=tr.approval_id,
        lifecycle_run_id=tr.lifecycle_run_id,
    )

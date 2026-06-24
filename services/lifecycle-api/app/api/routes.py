from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.domain.phase_machine import ARTIFACT_TYPES, MVP_PHASE_ORDER
from app.schemas import (
    AgentInfo,
    Application,
    ApplicationDetail,
    Approval,
    ApprovalDetail,
    Artifact,
    ArtifactDetail,
    CreateApplicationRequest,
    DecisionRequest,
    EvalResultResponse,
    ItemsResponse,
    LifecycleRecord,
    LifecycleRun,
    LifecycleRunDetail,
    LifecycleTransition,
    ReadinessSummary,
    Risk,
    RiskBlockingSummary,
    StartLifecycleRunRequest,
    SubmitEvalRequest,
    ToolRequestCreate,
    ToolRequestResponse,
    TraceSummary,
    UpdateApplicationRequest,
)
from app.api.tool_helpers import tool_request_response
from app.services.agent_registry import AgentRegistryService
from app.services.approval_service import ApprovalService
from app.services.artifact_store import ArtifactStoreService
from app.services.eval_service import EvalService
from app.services.lifecycle import ApplicationService, LifecycleWorkflowService
from app.services.risk_service import RiskService
from app.services.tool_gateway import ToolGatewayService

router = APIRouter()
app_service = ApplicationService()
workflow_service = LifecycleWorkflowService()
artifact_store = ArtifactStoreService()
agent_registry = AgentRegistryService()
approval_service = ApprovalService()
tool_gateway = ToolGatewayService()


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "lifecycle-api", "version": "0.1.0"}


@router.get("/lifecycle/phases")
async def list_mvp_phases() -> dict:
    return {
        "phases": [phase.value for phase in MVP_PHASE_ORDER],
        "artifact_types": list(ARTIFACT_TYPES),
    }


@router.get("/agents", response_model=ItemsResponse)
async def list_agents() -> ItemsResponse:
    return ItemsResponse(items=agent_registry.list_agents())


@router.get("/agents/{agent_name}", response_model=AgentInfo)
async def get_agent(agent_name: str) -> AgentInfo:
    agent = agent_registry.get_agent(agent_name)
    if agent is None:
        raise HTTPException(status_code=404, detail="agent not found")
    return agent


@router.post("/applications", response_model=Application, status_code=status.HTTP_201_CREATED)
async def create_application(
    payload: CreateApplicationRequest,
    db: AsyncSession = Depends(get_db),
) -> Application:
    application = await app_service.create(db, payload)
    return Application.model_validate(application)


@router.get("/applications", response_model=ItemsResponse)
async def list_applications(
    status_filter: str | None = Query(default=None, alias="status"),
    db: AsyncSession = Depends(get_db),
) -> ItemsResponse:
    items = await app_service.list(db, status_filter)
    return ItemsResponse(items=[Application.model_validate(item) for item in items])


@router.get("/applications/{application_id}", response_model=ApplicationDetail)
async def get_application(application_id: UUID, db: AsyncSession = Depends(get_db)) -> ApplicationDetail:
    application = await app_service.get(db, application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="application not found")

    lifecycle_record = None
    if application.lifecycle_record:
        lifecycle_record = LifecycleRecord.model_validate(application.lifecycle_record)

    latest_artifacts = [
        Artifact.model_validate(artifact) for artifact in getattr(application, "latest_artifacts", [])
    ]
    return ApplicationDetail(
        **Application.model_validate(application).model_dump(),
        lifecycle_record=lifecycle_record,
        latest_artifacts=latest_artifacts,
    )


@router.patch("/applications/{application_id}", response_model=Application)
async def update_application(
    application_id: UUID,
    payload: UpdateApplicationRequest,
    db: AsyncSession = Depends(get_db),
) -> Application:
    application = await app_service.update(db, application_id, payload)
    if application is None:
        raise HTTPException(status_code=404, detail="application not found")
    return Application.model_validate(application)


@router.get("/applications/{application_id}/lifecycle-transitions", response_model=ItemsResponse)
async def list_lifecycle_transitions(
    application_id: UUID, db: AsyncSession = Depends(get_db)
) -> ItemsResponse:
    application = await app_service.get(db, application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="application not found")
    transitions = await workflow_service.list_transitions(db, application_id)
    return ItemsResponse(items=[LifecycleTransition.model_validate(t) for t in transitions])


@router.post(
    "/applications/{application_id}/lifecycle-runs",
    response_model=LifecycleRun,
    status_code=status.HTTP_202_ACCEPTED,
)
async def start_lifecycle_run(
    application_id: UUID,
    payload: StartLifecycleRunRequest,
    db: AsyncSession = Depends(get_db),
) -> LifecycleRun:
    application = await app_service.get(db, application_id)
    if application is None:
        raise HTTPException(status_code=404, detail="application not found")

    run = await workflow_service.start_run(
        db,
        application,
        payload.input_text,
        payload.input_refs,
        payload.workflow_name,
    )
    return LifecycleRun.model_validate(run)


@router.get("/applications/{application_id}/lifecycle-runs", response_model=ItemsResponse)
async def list_lifecycle_runs(application_id: UUID, db: AsyncSession = Depends(get_db)) -> ItemsResponse:
    from sqlalchemy import select

    from app.models import LifecycleRun as LifecycleRunModel

    result = await db.execute(
        select(LifecycleRunModel)
        .where(LifecycleRunModel.application_id == application_id)
        .order_by(LifecycleRunModel.created_at.desc())
    )
    items = [LifecycleRun.model_validate(run) for run in result.scalars().all()]
    return ItemsResponse(items=items)


@router.get("/lifecycle-runs/{run_id}", response_model=LifecycleRunDetail)
async def get_lifecycle_run(run_id: UUID, db: AsyncSession = Depends(get_db)) -> LifecycleRunDetail:
    from app.schemas import AgentRun

    run = await workflow_service.get_run_detail(db, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="lifecycle run not found")

    eval_service = EvalService(db)
    readiness = await eval_service.readiness_score(run_id)

    return LifecycleRunDetail(
        **LifecycleRun.model_validate(run).model_dump(),
        agent_runs=[AgentRun.model_validate(item) for item in getattr(run, "agent_runs_list", [])],
        artifacts=[Artifact.model_validate(item) for item in getattr(run, "artifacts_list", [])],
        risks=[Risk.model_validate(item) for item in getattr(run, "risks_list", [])],
        approvals=[Approval.model_validate(item) for item in getattr(run, "approvals_list", [])],
        transitions=[LifecycleTransition.model_validate(item) for item in getattr(run, "transitions_list", [])],
        readiness_score=readiness["readiness_score"],
        eval_results=[EvalResultResponse(**item) for item in readiness["evals"]],
    )


@router.post(
    "/lifecycle-runs/{run_id}/evals",
    response_model=EvalResultResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_eval(
    run_id: UUID,
    payload: SubmitEvalRequest,
    db: AsyncSession = Depends(get_db),
) -> EvalResultResponse:
    eval_service = EvalService(db)
    try:
        row = await eval_service.submit_eval(
            run_id=run_id,
            metric_name=payload.metric_name,
            score=payload.score,
            notes=payload.notes,
            evaluator=payload.evaluator,
        )
    except LookupError:
        raise HTTPException(status_code=404, detail="lifecycle run not found") from None
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    serialized = EvalService._serialize(row)
    return EvalResultResponse(
        id=UUID(serialized["id"]),
        metric_name=serialized["metric_name"],
        score=serialized["score"],
        notes=serialized["notes"],
        evaluator=serialized["evaluator"],
        created_at=row.created_at,
    )


@router.get("/lifecycle-runs/{run_id}/evals", response_model=ItemsResponse)
async def list_evals(run_id: UUID, db: AsyncSession = Depends(get_db)) -> ItemsResponse:
    eval_service = EvalService(db)
    evals = await eval_service.list_evals(run_id)
    items = [
        EvalResultResponse(
            id=row.id,
            metric_name=row.metric_name,
            score=float(row.score) if row.score is not None else None,
            notes=(row.details or {}).get("notes") if isinstance(row.details, dict) else None,
            evaluator=row.evaluator,
            created_at=row.created_at,
        )
        for row in evals
    ]
    return ItemsResponse(items=items)


@router.get("/lifecycle-runs/{run_id}/readiness", response_model=ReadinessSummary)
async def get_readiness(run_id: UUID, db: AsyncSession = Depends(get_db)) -> ReadinessSummary:
    eval_service = EvalService(db)
    summary = await eval_service.readiness_score(run_id)
    return ReadinessSummary(
        run_id=UUID(summary["run_id"]),
        readiness_score=summary["readiness_score"],
        metrics_scored=summary["metrics_scored"],
        metrics_required=summary["metrics_required"],
        complete=summary["complete"],
        evals=[EvalResultResponse(**item) for item in summary["evals"]],
    )


@router.get("/applications/{application_id}/artifacts", response_model=ItemsResponse)
async def list_artifacts(
    application_id: UUID,
    artifact_type: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> ItemsResponse:
    items = await artifact_store.list_by_application(db, application_id, artifact_type)
    return ItemsResponse(items=[Artifact.model_validate(item) for item in items])


@router.get("/artifacts/{artifact_id}", response_model=ArtifactDetail)
async def get_artifact(artifact_id: UUID, db: AsyncSession = Depends(get_db)) -> ArtifactDetail:
    stored = await artifact_store.get_with_content(db, artifact_id)
    if stored is None:
        raise HTTPException(status_code=404, detail="artifact not found")

    return ArtifactDetail(
        **Artifact.model_validate(stored.artifact).model_dump(),
        metadata=stored.metadata,
        content=stored.content,
    )


@router.get("/approvals/{approval_id}", response_model=ApprovalDetail)
async def get_approval(approval_id: UUID, db: AsyncSession = Depends(get_db)) -> ApprovalDetail:
    approval, tool_request, lifecycle_run = await approval_service.get_detail(db, approval_id)
    if approval is None:
        raise HTTPException(status_code=404, detail="approval not found")

    linked = tool_request_response(tool_request) if tool_request else None
    run_status = None
    if lifecycle_run:
        run_status = (
            lifecycle_run.status.value
            if hasattr(lifecycle_run.status, "value")
            else str(lifecycle_run.status)
        )
    return ApprovalDetail(
        **Approval.model_validate(approval).model_dump(),
        application_id=approval.application_id,
        lifecycle_run_id=approval.lifecycle_run_id,
        requested_by=approval.requested_by,
        approver=approval.approver,
        decision_reason=approval.decision_reason,
        request_payload=approval.request_payload,
        linked_tool_request=linked,
        lifecycle_run_status=run_status,
    )


@router.get("/approvals", response_model=ItemsResponse)
async def list_approvals(
    status_filter: str | None = Query(default=None, alias="status"),
    db: AsyncSession = Depends(get_db),
) -> ItemsResponse:
    from sqlalchemy import select

    from app.models import Approval as ApprovalModel
    from app.models import ApprovalStatus

    query = select(ApprovalModel).order_by(ApprovalModel.requested_at.desc())
    if status_filter:
        query = query.where(ApprovalModel.status == ApprovalStatus(status_filter))
    result = await db.execute(query)
    return ItemsResponse(items=[Approval.model_validate(item) for item in result.scalars().all()])


@router.post("/approvals/{approval_id}/approve", response_model=Approval)
async def approve(
    approval_id: UUID,
    payload: DecisionRequest | None = None,
    db: AsyncSession = Depends(get_db),
) -> Approval:
    try:
        approval = await approval_service.approve(
            db,
            approval_id,
            reason=payload.reason if payload else None,
            decided_by=payload.decided_by if payload else None,
        )
    except LookupError:
        raise HTTPException(status_code=404, detail="approval not found") from None
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return Approval.model_validate(approval)


@router.post("/approvals/{approval_id}/reject", response_model=Approval)
async def reject(
    approval_id: UUID,
    payload: DecisionRequest | None = None,
    db: AsyncSession = Depends(get_db),
) -> Approval:
    try:
        approval = await approval_service.reject(
            db,
            approval_id,
            reason=payload.reason if payload else None,
            decided_by=payload.decided_by if payload else None,
        )
    except LookupError:
        raise HTTPException(status_code=404, detail="approval not found") from None
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return Approval.model_validate(approval)


@router.post("/tool-requests", response_model=ToolRequestResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_tool_request(
    payload: ToolRequestCreate,
    db: AsyncSession = Depends(get_db),
) -> ToolRequestResponse:
    tool_request = await tool_gateway.execute_tool_request(
        db,
        application_id=payload.application_id,
        lifecycle_run_id=payload.lifecycle_run_id,
        agent_run_id=payload.agent_run_id,
        tool_name=payload.tool_name,
        action=payload.action,
        input_params=payload.input_params,
    )
    return tool_request_response(tool_request)


@router.get("/tool-requests", response_model=ItemsResponse)
async def list_tool_requests(
    application_id: UUID | None = None,
    lifecycle_run_id: UUID | None = None,
    db: AsyncSession = Depends(get_db),
) -> ItemsResponse:
    items = await tool_gateway.list_tool_requests(
        db, application_id=application_id, lifecycle_run_id=lifecycle_run_id
    )
    return ItemsResponse(items=[tool_request_response(item) for item in items])


@router.get("/tool-requests/{tool_request_id}", response_model=ToolRequestResponse)
async def get_tool_request(tool_request_id: UUID, db: AsyncSession = Depends(get_db)) -> ToolRequestResponse:
    tool_request = await tool_gateway.get_tool_request(db, tool_request_id)
    if tool_request is None:
        raise HTTPException(status_code=404, detail="tool request not found")
    return tool_request_response(tool_request)


@router.get("/applications/{application_id}/risks", response_model=ItemsResponse)
async def list_risks(
    application_id: UUID,
    status_filter: str | None = Query(default=None, alias="status"),
    severity: str | None = None,
    lifecycle_run_id: UUID | None = None,
    db: AsyncSession = Depends(get_db),
) -> ItemsResponse:
    risk_service = RiskService(db)
    items = await risk_service.list_risks(
        application_id=application_id,
        lifecycle_run_id=lifecycle_run_id,
        severity=severity,
        status=status_filter,
    )
    return ItemsResponse(items=[Risk.model_validate(item) for item in items])


@router.get(
    "/applications/{application_id}/risks/blocking",
    response_model=RiskBlockingSummary,
)
async def get_blocking_risks(
    application_id: UUID,
    lifecycle_run_id: UUID | None = None,
    db: AsyncSession = Depends(get_db),
) -> RiskBlockingSummary:
    risk_service = RiskService(db)
    blocking = await risk_service.get_blocking_risks(
        application_id=application_id,
        lifecycle_run_id=lifecycle_run_id,
    )
    return RiskBlockingSummary(
        application_id=application_id,
        lifecycle_run_id=lifecycle_run_id,
        blocking_count=len(blocking),
        blocks_approval=len(blocking) > 0,
        risks=[Risk.model_validate(r) for r in blocking],
    )


@router.get("/agent-runs/{agent_run_id}/trace", response_model=TraceSummary)
async def get_agent_run_trace(agent_run_id: UUID, db: AsyncSession = Depends(get_db)) -> TraceSummary:
    from sqlalchemy import select

    from app.models import AgentRun as AgentRunModel

    result = await db.execute(select(AgentRunModel).where(AgentRunModel.id == agent_run_id))
    agent_run = result.scalar_one_or_none()
    if agent_run is None:
        raise HTTPException(status_code=404, detail="agent run not found")

    return TraceSummary(
        trace_id=agent_run.trace_id or "unknown",
        lifecycle_run_id=agent_run.lifecycle_run_id,
        spans=[
            {
                "agent_name": agent_run.agent_name,
                "status": agent_run.status.value,
                "model": agent_run.model,
                "started_at": agent_run.started_at.isoformat() if agent_run.started_at else None,
                "completed_at": agent_run.completed_at.isoformat() if agent_run.completed_at else None,
            }
        ],
    )

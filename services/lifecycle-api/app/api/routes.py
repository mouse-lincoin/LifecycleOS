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
    Artifact,
    ArtifactDetail,
    CreateApplicationRequest,
    DecisionRequest,
    ItemsResponse,
    LifecycleRecord,
    LifecycleRun,
    LifecycleRunDetail,
    LifecycleTransition,
    Risk,
    StartLifecycleRunRequest,
    TraceSummary,
    UpdateApplicationRequest,
)
from app.services.agent_registry import AgentRegistryService
from app.services.artifact_store import ArtifactStoreService
from app.services.lifecycle import ApplicationService, LifecycleWorkflowService

router = APIRouter()
app_service = ApplicationService()
workflow_service = LifecycleWorkflowService()
artifact_store = ArtifactStoreService()
agent_registry = AgentRegistryService()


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

    return LifecycleRunDetail(
        **LifecycleRun.model_validate(run).model_dump(),
        agent_runs=[AgentRun.model_validate(item) for item in getattr(run, "agent_runs_list", [])],
        artifacts=[Artifact.model_validate(item) for item in getattr(run, "artifacts_list", [])],
        risks=[Risk.model_validate(item) for item in getattr(run, "risks_list", [])],
        approvals=[Approval.model_validate(item) for item in getattr(run, "approvals_list", [])],
        transitions=[LifecycleTransition.model_validate(item) for item in getattr(run, "transitions_list", [])],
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
    from datetime import UTC, datetime

    from sqlalchemy import select

    from app.models import Approval as ApprovalModel
    from app.models import ApprovalStatus, AuditEvent

    result = await db.execute(select(ApprovalModel).where(ApprovalModel.id == approval_id))
    approval = result.scalar_one_or_none()
    if approval is None:
        raise HTTPException(status_code=404, detail="approval not found")
    if approval.status != ApprovalStatus.pending:
        raise HTTPException(status_code=409, detail="approval is not pending")

    approval.status = ApprovalStatus.approved
    approval.decided_at = datetime.now(UTC)
    approval.approver = payload.decided_by if payload else None
    approval.decision_reason = payload.reason if payload else None
    db.add(
        AuditEvent(
            application_id=approval.application_id,
            actor_type="user",
            actor_id=approval.approver,
            event_type="approval.approved",
            subject_type="approval",
            subject_id=approval.id,
            event={"reason": approval.decision_reason},
        )
    )
    await db.commit()
    await db.refresh(approval)
    return Approval.model_validate(approval)


@router.post("/approvals/{approval_id}/reject", response_model=Approval)
async def reject(
    approval_id: UUID,
    payload: DecisionRequest | None = None,
    db: AsyncSession = Depends(get_db),
) -> Approval:
    from datetime import UTC, datetime

    from sqlalchemy import select

    from app.models import Approval as ApprovalModel
    from app.models import ApprovalStatus, AuditEvent

    result = await db.execute(select(ApprovalModel).where(ApprovalModel.id == approval_id))
    approval = result.scalar_one_or_none()
    if approval is None:
        raise HTTPException(status_code=404, detail="approval not found")
    if approval.status != ApprovalStatus.pending:
        raise HTTPException(status_code=409, detail="approval is not pending")

    approval.status = ApprovalStatus.rejected
    approval.decided_at = datetime.now(UTC)
    approval.approver = payload.decided_by if payload else None
    approval.decision_reason = payload.reason if payload else None
    db.add(
        AuditEvent(
            application_id=approval.application_id,
            actor_type="user",
            actor_id=approval.approver,
            event_type="approval.rejected",
            subject_type="approval",
            subject_id=approval.id,
            event={"reason": approval.decision_reason},
        )
    )
    await db.commit()
    await db.refresh(approval)
    return Approval.model_validate(approval)


@router.get("/applications/{application_id}/risks", response_model=ItemsResponse)
async def list_risks(
    application_id: UUID,
    status_filter: str | None = Query(default=None, alias="status"),
    db: AsyncSession = Depends(get_db),
) -> ItemsResponse:
    from sqlalchemy import select

    from app.models import Risk as RiskModel
    from app.models import RiskStatus

    query = select(RiskModel).where(RiskModel.application_id == application_id)
    if status_filter:
        query = query.where(RiskModel.status == RiskStatus(status_filter))
    result = await db.execute(query.order_by(RiskModel.created_at.desc()))
    return ItemsResponse(items=[Risk.model_validate(item) for item in result.scalars().all()])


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

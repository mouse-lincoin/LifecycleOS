from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

ROOT = Path(__file__).resolve().parents[3]
PACKAGES = ROOT / "packages" / "lifecycle-schemas"
AGENT_RT = ROOT / "services" / "agent-runtime"
for path in (ROOT, PACKAGES, AGENT_RT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from agent_runtime.mock_executor import MockAgentExecutor  # noqa: E402
from agent_runtime.registry import AgentRegistry  # noqa: E402
from agent_runtime.validator import AgentOutputValidator  # noqa: E402

from app.core.logging import agent_run_id_var, lifecycle_run_id_var, trace_id_var  # noqa: E402
from app.domain.phase_machine import ARTIFACT_TYPES, MVP_PHASE_TRANSITIONS, phase_index  # noqa: E402
from app.models import (  # noqa: E402
    AgentRun,
    Application,
    Approval,
    ApprovalStatus,
    AuditEvent,
    LifecyclePhase,
    LifecycleRecord,
    LifecycleRun,
    LifecycleTransition,
    Risk,
    RiskSeverity,
    RiskStatus,
    RunStatus,
)
from app.services.artifact_store import ArtifactStoreService  # noqa: E402
from app.services.tool_gateway import ToolGatewayService  # noqa: E402


@dataclass
class OrchestratorResult:
    lifecycle_run: LifecycleRun
    stopped_early: bool = False
    failure_agent: str | None = None


class MvpOrchestrator:
    """Sprint 2 fixed workflow with agent registry, validation, and failure stop."""

    AGENT_ORDER = [t.agent_name for t in MVP_PHASE_TRANSITIONS]

    def __init__(self) -> None:
        self.registry = AgentRegistry()
        self.validator = AgentOutputValidator()
        self.executor = MockAgentExecutor(self.registry)
        self.tool_gateway = ToolGatewayService()
        self.artifact_store = ArtifactStoreService()

    async def run(
        self,
        db: AsyncSession,
        application: Application,
        input_text: str,
        input_refs: list[str],
        workflow_name: str,
        requested_by: str | None = None,
    ) -> OrchestratorResult:
        trace_id = str(uuid4())
        trace_id_var.set(trace_id)

        record = application.lifecycle_record
        if record is None:
            record_result = await db.execute(
                select(LifecycleRecord).where(LifecycleRecord.application_id == application.id)
            )
            record = record_result.scalar_one_or_none()

        lifecycle_run = LifecycleRun(
            application_id=application.id,
            workflow_name=workflow_name,
            input_text=input_text,
            input_refs=input_refs,
            requested_by=requested_by,
            status=RunStatus.running,
            current_step=self.AGENT_ORDER[0],
            phase_from=LifecyclePhase.idea,
            trace_id=trace_id,
            started_at=datetime.now(UTC),
        )
        db.add(lifecycle_run)
        await db.flush()
        lifecycle_run_id_var.set(str(lifecycle_run.id))

        if record:
            record.status = RunStatus.running
            record.context = {**record.context, "latest_run_id": str(lifecycle_run.id)}

        await self._record_transition(
            db,
            lifecycle_run=lifecycle_run,
            application_id=application.id,
            from_phase=LifecyclePhase.idea,
            to_phase=LifecyclePhase.idea,
            gate_name="run_started",
            gate_result={"input_text_length": len(input_text)},
            status=RunStatus.succeeded,
            created_by=requested_by,
        )

        prior_artifact_types: list[str] = []
        last_output = None

        for transition in MVP_PHASE_TRANSITIONS:
            lifecycle_run.current_step = transition.agent_name
            contract = self.registry.get_or_raise(transition.agent_name)

            agent_run = AgentRun(
                lifecycle_run_id=lifecycle_run.id,
                application_id=application.id,
                agent_name=transition.agent_name,
                agent_version=contract.contract_version,
                status=RunStatus.running,
                model="mock-agent-runtime-v0",
                trace_id=trace_id,
                input_hash=hashlib.sha256(input_text.encode()).hexdigest(),
                prompt_version=contract.contract_version,
                started_at=datetime.now(UTC),
            )
            db.add(agent_run)
            await db.flush()
            agent_run_id_var.set(str(agent_run.id))

            exec_result = self.executor.execute(
                transition.agent_name,
                input_text=input_text,
                application_name=application.name,
                lifecycle_run_id=str(lifecycle_run.id),
                agent_run_id=str(agent_run.id),
                prior_artifacts=prior_artifact_types,
            )
            validation = self.validator.validate(exec_result.raw_output)

            if not validation.valid or validation.output is None:
                agent_run.status = RunStatus.failed
                agent_run.completed_at = datetime.now(UTC)
                agent_run.error_message = "; ".join(validation.errors or ["unknown validation error"])
                agent_run.raw_output_ref = self._store_raw_output(application.id, agent_run.id, exec_result.raw_output)

                await self._record_transition(
                    db,
                    lifecycle_run=lifecycle_run,
                    application_id=application.id,
                    from_phase=transition.from_phase,
                    to_phase=transition.from_phase,
                    gate_name=f"{transition.gate_name}_schema",
                    gate_result={"passed": False, "errors": validation.errors},
                    status=RunStatus.failed,
                    created_by=transition.agent_name,
                )

                lifecycle_run.status = RunStatus.failed
                lifecycle_run.error_message = f"Agent {transition.agent_name} output failed schema validation"
                lifecycle_run.completed_at = datetime.now(UTC)
                if record:
                    record.status = RunStatus.failed

                db.add(
                    AuditEvent(
                        application_id=application.id,
                        actor_type="orchestrator",
                        actor_id="mvp_orchestrator_v2",
                        event_type="agent_run.schema_failed",
                        subject_type="agent_run",
                        subject_id=agent_run.id,
                        event={"errors": validation.errors, "agent_name": transition.agent_name},
                    )
                )
                await db.commit()
                await db.refresh(lifecycle_run)
                return OrchestratorResult(
                    lifecycle_run=lifecycle_run, stopped_early=True, failure_agent=transition.agent_name
                )

            output = validation.output
            last_output = output
            if output.is_blocking():
                agent_run.status = RunStatus.failed
                agent_run.completed_at = datetime.now(UTC)
                agent_run.error_message = "Agent returned blocking fail status"
                agent_run.output_summary = output.summary
                lifecycle_run.status = RunStatus.failed
                lifecycle_run.error_message = f"Agent {transition.agent_name} returned status=fail"
                lifecycle_run.completed_at = datetime.now(UTC)
                if record:
                    record.status = RunStatus.failed
                await db.commit()
                await db.refresh(lifecycle_run)
                return OrchestratorResult(
                    lifecycle_run=lifecycle_run, stopped_early=True, failure_agent=transition.agent_name
                )

            await self.tool_gateway.execute_tool_request(
                db,
                application_id=application.id,
                lifecycle_run_id=lifecycle_run.id,
                agent_run_id=agent_run.id,
                tool_name="docs_reader",
                action="search_docs",
                input_params={"query_or_uri": input_text[:120]},
                requested_by=requested_by or "orchestrator",
            )

            await self.tool_gateway.execute_tool_request(
                db,
                application_id=application.id,
                lifecycle_run_id=lifecycle_run.id,
                agent_run_id=agent_run.id,
                tool_name="artifact_writer",
                action="write_artifact",
                input_params={
                    "application_id": str(application.id),
                    "artifact_type": transition.artifact_type,
                    "content": exec_result.markdown_draft,
                },
                requested_by=requested_by or "orchestrator",
            )

            stored = await self.artifact_store.save(
                db,
                application_id=application.id,
                artifact_type=transition.artifact_type,
                content=exec_result.markdown_draft,
                lifecycle_run_id=lifecycle_run.id,
                agent_run_id=agent_run.id,
                title=output.title,
                summary=output.summary,
                metadata={
                    "structured_output": output.model_dump(),
                    "gate_name": transition.gate_name,
                    "agent_name": transition.agent_name,
                    "contract_version": contract.contract_version,
                },
                created_by=requested_by,
            )

            agent_run.status = RunStatus.succeeded
            agent_run.completed_at = datetime.now(UTC)
            agent_run.output_summary = output.summary
            prior_artifact_types.append(transition.artifact_type)

            await self._record_transition(
                db,
                lifecycle_run=lifecycle_run,
                application_id=application.id,
                from_phase=transition.from_phase,
                to_phase=transition.to_phase,
                gate_name=transition.gate_name,
                gate_result={"passed": True, "artifact_id": str(stored.artifact.id), "status": output.status},
                status=RunStatus.succeeded,
                created_by=transition.agent_name,
            )

            if record:
                record.current_phase = transition.to_phase
                record.phase_index = phase_index(transition.to_phase)

            lifecycle_run.phase_from = transition.from_phase
            lifecycle_run.phase_to = transition.to_phase

            for risk_item in output.risks:
                db.add(
                    Risk(
                        application_id=application.id,
                        lifecycle_run_id=lifecycle_run.id,
                        source_agent_run_id=agent_run.id,
                        severity=RiskSeverity(risk_item.severity),
                        risk_type=risk_item.type,
                        title=risk_item.title,
                        description=risk_item.description or risk_item.title,
                        mitigation=risk_item.mitigation,
                        owner=risk_item.owner,
                        status=RiskStatus.open,
                    )
                )

        approval = Approval(
            application_id=application.id,
            lifecycle_run_id=lifecycle_run.id,
            approval_type="lifecycle_review",
            subject_type="lifecycle_run",
            subject_id=lifecycle_run.id,
            requested_by=requested_by,
            status=ApprovalStatus.pending,
            request_payload={
                "artifact_types": list(ARTIFACT_TYPES),
                "requires_approval": bool(last_output.requires_approval) if last_output else True,
            },
        )
        db.add(approval)

        lifecycle_run.status = RunStatus.waiting_approval
        lifecycle_run.current_step = "review_agent"
        if record:
            record.status = RunStatus.waiting_approval
            record.current_phase = LifecyclePhase.approved_backlog
            record.phase_index = phase_index(LifecyclePhase.approved_backlog)

        db.add(
            AuditEvent(
                application_id=application.id,
                actor_type="orchestrator",
                actor_id="mvp_orchestrator_v2",
                event_type="lifecycle_run.waiting_approval",
                subject_type="lifecycle_run",
                subject_id=lifecycle_run.id,
                event={"trace_id": trace_id, "artifact_count": len(prior_artifact_types)},
            )
        )

        await db.commit()
        await db.refresh(lifecycle_run)
        return OrchestratorResult(lifecycle_run=lifecycle_run)

    def _store_raw_output(self, application_id: UUID, agent_run_id: UUID, raw: dict) -> str:
        from app.core.config import get_settings

        base = Path(get_settings().artifact_storage_path) / str(application_id) / "failed" / str(agent_run_id)
        base.mkdir(parents=True, exist_ok=True)
        path = base / "raw_output.json"
        path.write_text(json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8")
        return str(path)

    async def get_run_detail(self, db: AsyncSession, run_id: UUID) -> LifecycleRun | None:
        result = await db.execute(select(LifecycleRun).where(LifecycleRun.id == run_id))
        run = result.scalar_one_or_none()
        if run is None:
            return None

        agent_runs = await db.execute(select(AgentRun).where(AgentRun.lifecycle_run_id == run_id))
        artifacts = await self.artifact_store.list_by_application(db, run.application_id)
        run_artifacts = [a for a in artifacts if a.lifecycle_run_id == run_id]
        risks = await db.execute(select(Risk).where(Risk.lifecycle_run_id == run_id))
        approvals = await db.execute(select(Approval).where(Approval.lifecycle_run_id == run_id))
        transitions = await db.execute(
            select(LifecycleTransition)
            .where(LifecycleTransition.lifecycle_run_id == run_id)
            .order_by(LifecycleTransition.created_at)
        )

        run.agent_runs_list = list(agent_runs.scalars().all())  # type: ignore[attr-defined]
        run.artifacts_list = run_artifacts  # type: ignore[attr-defined]
        run.risks_list = list(risks.scalars().all())  # type: ignore[attr-defined]
        run.approvals_list = list(approvals.scalars().all())  # type: ignore[attr-defined]
        run.transitions_list = list(transitions.scalars().all())  # type: ignore[attr-defined]
        return run

    async def list_transitions(self, db: AsyncSession, application_id: UUID) -> list[LifecycleTransition]:
        result = await db.execute(
            select(LifecycleTransition)
            .where(LifecycleTransition.application_id == application_id)
            .order_by(LifecycleTransition.created_at.desc())
        )
        return list(result.scalars().all())

    async def _record_transition(
        self,
        db: AsyncSession,
        *,
        lifecycle_run: LifecycleRun,
        application_id: UUID,
        from_phase: LifecyclePhase,
        to_phase: LifecyclePhase,
        gate_name: str,
        gate_result: dict,
        status: RunStatus,
        created_by: str | None,
    ) -> LifecycleTransition:
        transition = LifecycleTransition(
            lifecycle_run_id=lifecycle_run.id,
            application_id=application_id,
            from_phase=from_phase,
            to_phase=to_phase,
            gate_name=gate_name,
            gate_result=gate_result,
            status=status,
            created_by=created_by,
        )
        db.add(transition)
        await db.flush()
        return transition

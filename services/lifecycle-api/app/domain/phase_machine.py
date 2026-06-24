from __future__ import annotations

from dataclasses import dataclass

from app.models import LifecyclePhase


@dataclass(frozen=True)
class PhaseTransitionDef:
    from_phase: LifecyclePhase
    to_phase: LifecyclePhase
    gate_name: str
    agent_name: str
    artifact_type: str


# Fixed MVP workflow: idea -> requirement -> ... -> approved_backlog
MVP_PHASE_TRANSITIONS: tuple[PhaseTransitionDef, ...] = (
    PhaseTransitionDef(
        from_phase=LifecyclePhase.idea,
        to_phase=LifecyclePhase.requirement,
        gate_name="input_completeness",
        agent_name="prd_agent",
        artifact_type="prd",
    ),
    PhaseTransitionDef(
        from_phase=LifecyclePhase.requirement,
        to_phase=LifecyclePhase.technical_design,
        gate_name="prd_completeness",
        agent_name="architecture_agent",
        artifact_type="architecture_design",
    ),
    PhaseTransitionDef(
        from_phase=LifecyclePhase.technical_design,
        to_phase=LifecyclePhase.development_planning,
        gate_name="architecture_executability",
        agent_name="engineering_agent",
        artifact_type="engineering_plan",
    ),
    PhaseTransitionDef(
        from_phase=LifecyclePhase.development_planning,
        to_phase=LifecyclePhase.testing_planning,
        gate_name="backlog_readiness",
        agent_name="qa_agent",
        artifact_type="test_plan",
    ),
    PhaseTransitionDef(
        from_phase=LifecyclePhase.testing_planning,
        to_phase=LifecyclePhase.release_planning,
        gate_name="qa_coverage",
        agent_name="release_agent",
        artifact_type="release_plan",
    ),
    PhaseTransitionDef(
        from_phase=LifecyclePhase.release_planning,
        to_phase=LifecyclePhase.approved_backlog,
        gate_name="release_readiness",
        agent_name="review_agent",
        artifact_type="review_summary",
    ),
)

MVP_PHASE_ORDER: list[LifecyclePhase] = [LifecyclePhase.idea] + [t.to_phase for t in MVP_PHASE_TRANSITIONS]

ARTIFACT_TYPES: tuple[str, ...] = tuple(t.artifact_type for t in MVP_PHASE_TRANSITIONS)


def phase_index(phase: LifecyclePhase) -> int:
    return MVP_PHASE_ORDER.index(phase)


def transition_for_agent(agent_name: str) -> PhaseTransitionDef | None:
    for transition in MVP_PHASE_TRANSITIONS:
        if transition.agent_name == agent_name:
            return transition
    return None

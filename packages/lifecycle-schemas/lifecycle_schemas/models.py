from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class AgentDecision(BaseModel):
    id: str | None = None
    title: str
    rationale: str
    alternatives: list[str] = Field(default_factory=list)


class AgentRisk(BaseModel):
    severity: Literal["low", "medium", "high", "critical"]
    type: str
    title: str
    mitigation: str
    description: str | None = None
    owner: str | None = None


class AgentEvidence(BaseModel):
    source: str | None = None
    quote_or_reference: str | None = None


class NextAction(BaseModel):
    action: str
    owner: str
    priority: Literal["P0", "P1", "P2", "P3"] | None = None


class CommonAgentOutput(BaseModel):
    status: Literal["pass", "warn", "fail"]
    lifecycle_phase: Literal[
        "idea",
        "requirement",
        "technical_design",
        "development_planning",
        "testing_planning",
        "release_planning",
        "approved_backlog",
    ]
    artifact_type: str
    summary: str = Field(max_length=1200)
    risks: list[AgentRisk]
    next_actions: list[NextAction]
    title: str | None = None
    assumptions: list[str] = Field(default_factory=list)
    decisions: list[AgentDecision] = Field(default_factory=list)
    evidence: list[AgentEvidence] = Field(default_factory=list)
    requires_approval: bool | None = None

    def is_blocking(self) -> bool:
        return self.status == "fail"

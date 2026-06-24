from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

CONTRACTS_PATH = (
    Path(__file__).resolve().parents[3] / "packages" / "prompt-contracts" / "agent_prompt_contracts.yaml"
)


@dataclass
class AgentContract:
    name: str
    lifecycle_phase: str
    purpose: str
    inputs: list[str]
    output_artifact_type: str
    system_prompt: str
    quality_gate: list[str]
    contract_version: str


class AgentRegistry:
    def __init__(self, contracts_path: Path | None = None) -> None:
        path = contracts_path or CONTRACTS_PATH
        with path.open(encoding="utf-8") as f:
            raw = yaml.safe_load(f)
        self.contract_version: str = str(raw["contract_version"])
        self.shared_rules: list[str] = raw.get("shared_rules", [])
        self._agents: dict[str, AgentContract] = {}
        for name, spec in raw["agents"].items():
            self._agents[name] = AgentContract(
                name=name,
                lifecycle_phase=spec["lifecycle_phase"],
                purpose=spec["purpose"],
                inputs=spec.get("inputs", []),
                output_artifact_type=spec["output_artifact_type"],
                system_prompt=spec["system_prompt"].strip(),
                quality_gate=spec.get("quality_gate", []),
                contract_version=self.contract_version,
            )

    def list_agents(self) -> list[AgentContract]:
        return list(self._agents.values())

    def get(self, agent_name: str) -> AgentContract | None:
        return self._agents.get(agent_name)

    def get_or_raise(self, agent_name: str) -> AgentContract:
        contract = self.get(agent_name)
        if contract is None:
            raise KeyError(f"unknown agent: {agent_name}")
        return contract

    def to_public_dict(self, contract: AgentContract) -> dict[str, Any]:
        return {
            "name": contract.name,
            "lifecycle_phase": contract.lifecycle_phase,
            "purpose": contract.purpose,
            "inputs": contract.inputs,
            "output_artifact_type": contract.output_artifact_type,
            "quality_gate": contract.quality_gate,
            "contract_version": contract.contract_version,
            "system_prompt_preview": contract.system_prompt[:200] + "...",
        }

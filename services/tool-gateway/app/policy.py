from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

POLICY_PATH = Path(__file__).resolve().parents[3] / "packages" / "tool-contracts" / "tool_gateway_policy.yaml"


@dataclass
class ConnectorPolicy:
    risk_level: str
    allowed_actions: list[str]
    required_params: list[str]


@dataclass
class RiskPolicy:
    mvp_execution: str


class ToolPolicyLoader:
    def __init__(self, policy_path: Path | None = None) -> None:
        path = policy_path or POLICY_PATH
        with path.open(encoding="utf-8") as f:
            self._policy = yaml.safe_load(f)

    def get_connector(self, tool_name: str) -> ConnectorPolicy:
        connector = self._policy["connectors_v0"][tool_name]
        return ConnectorPolicy(
            risk_level=connector["risk_level"],
            allowed_actions=connector["allowed_actions"],
            required_params=connector["required_params"],
        )

    def get_risk_policy(self, risk_level: str) -> RiskPolicy:
        level = self._policy["risk_levels"][risk_level]
        return RiskPolicy(mvp_execution=level["mvp_execution"])

    def should_execute(self, risk_level: str) -> bool:
        policy = self.get_risk_policy(risk_level)
        return policy.mvp_execution in {"automatic", "automatic_if_policy_allows"}

    def requires_approval_only(self, risk_level: str) -> bool:
        policy = self.get_risk_policy(risk_level)
        return policy.mvp_execution in {
            "approval_request_only",
            "blocked_or_approval_request_only",
        }

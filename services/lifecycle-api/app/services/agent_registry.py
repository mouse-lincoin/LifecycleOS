from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
AGENT_RT = ROOT / "services" / "agent-runtime"
PACKAGES = ROOT / "packages" / "lifecycle-schemas"
for path in (AGENT_RT, PACKAGES):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from agent_runtime.registry import AgentRegistry  # noqa: E402

from app.schemas import AgentInfo


class AgentRegistryService:
    def __init__(self) -> None:
        self._registry = AgentRegistry()

    def list_agents(self) -> list[AgentInfo]:
        return [AgentInfo(**self._registry.to_public_dict(c)) for c in self._registry.list_agents()]

    def get_agent(self, agent_name: str) -> AgentInfo | None:
        contract = self._registry.get(agent_name)
        if contract is None:
            return None
        return AgentInfo(**self._registry.to_public_dict(contract))

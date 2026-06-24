from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from lifecycle_schemas import CommonAgentOutput


@dataclass
class ValidationResult:
    valid: bool
    output: CommonAgentOutput | None = None
    errors: list[str] | None = None


class AgentOutputValidator:
    def validate(self, payload: dict[str, Any]) -> ValidationResult:
        try:
            output = CommonAgentOutput.model_validate(payload)
            return ValidationResult(valid=True, output=output)
        except ValidationError as exc:
            return ValidationResult(
                valid=False,
                errors=[f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}" for err in exc.errors()],
            )

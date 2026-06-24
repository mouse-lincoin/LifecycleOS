"""Unit tests for Sprint 1 domain and artifact store logic."""

from pathlib import Path
from uuid import uuid4

import pytest

from app.domain.phase_machine import (
    ARTIFACT_TYPES,
    MVP_PHASE_ORDER,
    MVP_PHASE_TRANSITIONS,
    phase_index,
    transition_for_agent,
)
from app.services.artifact_store import LocalArtifactStorageBackend


def test_mvp_phase_order_covers_all_transitions() -> None:
    assert len(MVP_PHASE_TRANSITIONS) == 6
    assert len(ARTIFACT_TYPES) == 6
    assert MVP_PHASE_ORDER[0].value == "idea"
    assert MVP_PHASE_ORDER[-1].value == "approved_backlog"


def test_phase_index_monotonic() -> None:
    indices = [phase_index(phase) for phase in MVP_PHASE_ORDER]
    assert indices == list(range(len(indices)))


def test_transition_for_each_agent() -> None:
    for transition in MVP_PHASE_TRANSITIONS:
        found = transition_for_agent(transition.agent_name)
        assert found is not None
        assert found.artifact_type == transition.artifact_type


def test_local_artifact_storage_roundtrip(tmp_path: Path) -> None:
    backend = LocalArtifactStorageBackend(str(tmp_path))
    app_id = uuid4()
    content = "# PRD\n\nHello"
    metadata = {"artifact_type": "prd", "version": 1}

    uri = backend.write(app_id, "prd", 1, content, metadata)
    loaded_content, loaded_meta = backend.read(uri)

    assert loaded_content == content
    assert loaded_meta["artifact_type"] == "prd"
    assert (tmp_path / str(app_id) / "prd" / "v1" / "content.md").exists()
    assert (tmp_path / str(app_id) / "prd" / "v1" / "metadata.json").exists()

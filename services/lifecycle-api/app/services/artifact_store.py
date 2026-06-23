from __future__ import annotations

import hashlib
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import Artifact, ArtifactStatus, AuditEvent


@dataclass
class StoredArtifact:
    artifact: Artifact
    content: str
    metadata: dict[str, Any]


class ArtifactStorageBackend(ABC):
    @abstractmethod
    def write(
        self,
        application_id: UUID,
        artifact_type: str,
        version: int,
        content: str,
        metadata: dict[str, Any],
    ) -> str:
        """Persist content and metadata; return storage_uri."""

    @abstractmethod
    def read(self, storage_uri: str) -> tuple[str, dict[str, Any]]:
        """Return (content, metadata) for a storage_uri."""


class LocalArtifactStorageBackend(ArtifactStorageBackend):
    def __init__(self, base_path: str) -> None:
        self.base_path = Path(base_path)

    def _artifact_dir(self, application_id: UUID, artifact_type: str, version: int) -> Path:
        return self.base_path / str(application_id) / artifact_type / f"v{version}"

    def write(
        self,
        application_id: UUID,
        artifact_type: str,
        version: int,
        content: str,
        metadata: dict[str, Any],
    ) -> str:
        target = self._artifact_dir(application_id, artifact_type, version)
        target.mkdir(parents=True, exist_ok=True)
        content_path = target / "content.md"
        metadata_path = target / "metadata.json"
        content_path.write_text(content, encoding="utf-8")
        metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
        return str(content_path.resolve())

    def read(self, storage_uri: str) -> tuple[str, dict[str, Any]]:
        content_path = Path(storage_uri.removeprefix("file://"))
        if not content_path.exists():
            raise FileNotFoundError(f"artifact content not found: {storage_uri}")
        metadata_path = content_path.parent / "metadata.json"
        metadata: dict[str, Any] = {}
        if metadata_path.exists():
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        return content_path.read_text(encoding="utf-8"), metadata


class ArtifactStoreService:
    ARTIFACT_TITLES = {
        "prd": "PRD",
        "architecture_design": "Architecture Design",
        "engineering_plan": "Engineering Plan",
        "test_plan": "Test Plan",
        "release_plan": "Release Plan",
        "review_summary": "Review Summary",
    }

    def __init__(self, backend: ArtifactStorageBackend | None = None) -> None:
        settings = get_settings()
        self.backend = backend or LocalArtifactStorageBackend(settings.artifact_storage_path)

    async def next_version(self, db: AsyncSession, application_id: UUID, artifact_type: str) -> int:
        result = await db.execute(
            select(func.max(Artifact.version)).where(
                Artifact.application_id == application_id,
                Artifact.artifact_type == artifact_type,
            )
        )
        current = result.scalar_one_or_none()
        return (current or 0) + 1

    async def save(
        self,
        db: AsyncSession,
        *,
        application_id: UUID,
        artifact_type: str,
        content: str,
        lifecycle_run_id: UUID | None = None,
        agent_run_id: UUID | None = None,
        title: str | None = None,
        summary: str | None = None,
        metadata: dict[str, Any] | None = None,
        created_by: str | None = None,
        status: ArtifactStatus = ArtifactStatus.draft,
    ) -> StoredArtifact:
        version = await self.next_version(db, application_id, artifact_type)
        checksum = hashlib.sha256(content.encode()).hexdigest()
        meta = metadata or {}
        meta.update(
            {
                "artifact_type": artifact_type,
                "version": version,
                "checksum_sha256": checksum,
                "lifecycle_run_id": str(lifecycle_run_id) if lifecycle_run_id else None,
                "agent_run_id": str(agent_run_id) if agent_run_id else None,
            }
        )

        storage_uri = self.backend.write(application_id, artifact_type, version, content, meta)
        artifact = Artifact(
            application_id=application_id,
            lifecycle_run_id=lifecycle_run_id,
            agent_run_id=agent_run_id,
            artifact_type=artifact_type,
            version=version,
            title=title or f"{self.ARTIFACT_TITLES.get(artifact_type, artifact_type)} v{version}",
            status=status,
            storage_uri=storage_uri,
            checksum_sha256=checksum,
            summary=summary,
            metadata_=meta,
            created_by=created_by,
        )
        db.add(artifact)
        await db.flush()

        db.add(
            AuditEvent(
                application_id=application_id,
                actor_type="artifact_store",
                actor_id="artifact_store_v0",
                event_type="artifact.saved",
                subject_type="artifact",
                subject_id=artifact.id,
                event={
                    "artifact_type": artifact_type,
                    "version": version,
                    "checksum_sha256": checksum,
                    "storage_uri": storage_uri,
                },
            )
        )
        return StoredArtifact(artifact=artifact, content=content, metadata=meta)

    async def get_with_content(self, db: AsyncSession, artifact_id: UUID) -> StoredArtifact | None:
        result = await db.execute(select(Artifact).where(Artifact.id == artifact_id))
        artifact = result.scalar_one_or_none()
        if artifact is None:
            return None
        content, metadata = self.backend.read(artifact.storage_uri)
        return StoredArtifact(artifact=artifact, content=content, metadata=metadata)

    async def list_by_application(
        self,
        db: AsyncSession,
        application_id: UUID,
        artifact_type: str | None = None,
    ) -> list[Artifact]:
        query = select(Artifact).where(Artifact.application_id == application_id)
        if artifact_type:
            query = query.where(Artifact.artifact_type == artifact_type)
        result = await db.execute(query.order_by(Artifact.artifact_type, Artifact.version.desc()))
        return list(result.scalars().all())

    async def latest_by_types(
        self, db: AsyncSession, application_id: UUID, artifact_types: list[str]
    ) -> list[Artifact]:
        latest: list[Artifact] = []
        for artifact_type in artifact_types:
            result = await db.execute(
                select(Artifact)
                .where(
                    Artifact.application_id == application_id,
                    Artifact.artifact_type == artifact_type,
                )
                .order_by(Artifact.version.desc())
                .limit(1)
            )
            item = result.scalar_one_or_none()
            if item:
                latest.append(item)
        return latest

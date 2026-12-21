from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from runtime_agent.manifest import Architecture, Manifest, Profile

CommitSha = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{40}$")]
Digest = Annotated[str, StringConstraints(pattern=r"^sha256:[0-9a-f]{64}$")]
PackageStatus = Literal["untracked", "awaiting_image", "awaiting_approval", "approved"]
HostingStatus = Literal[
    "unchecked", "source_only", "manifest_missing", "issues", "check_unavailable", "package_review",
    "awaiting_approval", "approved", "installable", "unavailable",
]


class SourcePin(BaseModel):
    model_config = ConfigDict(extra="forbid")

    repository_url: str = Field(min_length=1, max_length=250)
    commit: CommitSha
    profile: Profile = "local"


class SourcePreview(SourcePin):
    manifest_digest: Digest | None = None
    build_issue: str | None = None


class BuildArtifact(BaseModel):
    id: int = Field(gt=0)
    architecture: Architecture
    digest: Digest


class BuildProgress(BaseModel):
    status: Literal["waiting", "queued", "running", "failed", "artifact_missing", "artifact_ready"] = "waiting"
    run_id: int | None = Field(default=None, gt=0)
    artifacts: list[BuildArtifact] = Field(default_factory=list)


class StagedImage(BaseModel):
    run_id: int = Field(gt=0)
    artifact: BuildArtifact
    image_id: Digest


class ReleaseView(BaseModel):
    source: SourcePreview
    manifest: Manifest
    build: BuildProgress
    stage: StagedImage | None
    status: PackageStatus

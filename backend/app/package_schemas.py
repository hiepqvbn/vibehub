from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, UUID4

from runtime_agent.manifest import Architecture, Manifest, Profile
from runtime_agent.protocol import CommitSha, Digest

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


class StagedImageRecord(StagedImage):
    candidate_id: UUID4 | None = None


class ReleaseView(BaseModel):
    source: SourcePreview
    manifest: Manifest
    build: BuildProgress
    stage: StagedImage | None
    status: PackageStatus
    browser_review_prepared: bool = False

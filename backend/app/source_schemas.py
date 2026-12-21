from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.package_schemas import CommitSha
from runtime_agent.manifest import Architecture, Profile


class RepositorySource(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    repository_url: str
    repository_id: int | None = None
    commit: CommitSha | None = None
    manifest_version: str | None = None
    release_tag: str | None = None


CheckGroup = Literal["application", "build", "runtime", "verification"]
CheckStatus = Literal["passed", "needs_attention", "missing", "unverified", "unsupported"]
CheckBlock = Literal["installation", "creator_build"]
CompatibilityStatus = Literal["ready_for_review", "needs_attention", "missing", "unavailable"]


class CompatibilityCheck(BaseModel):
    label: str
    status: CheckStatus
    detail: str
    key: str | None = None
    group: CheckGroup = "application"
    why: str | None = None
    action: str | None = None
    blocks: CheckBlock | None = None


class ManifestSummary(BaseModel):
    spec_version: str
    application_id: str
    version: str
    artifact: Literal["image", "recipe"]
    architectures: list[Architecture]
    internal_port: int
    health_path: str
    storage_paths: list[str]
    ingress: Literal["loopback", "instance_gateway"]
    egress: Literal["deny", "allow"]
    declared_authentication: Literal["none", "standalone"]
    runtime_authentication: Literal["none", "standalone"] | None


class CompatibilityReport(BaseModel):
    profile: Profile
    status: CompatibilityStatus
    manifest: ManifestSummary | None = None
    checks: list[CompatibilityCheck] = Field(default_factory=list)
    commit: CommitSha | None = None
    build_run_id: int | None = Field(default=None, gt=0)

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.package_schemas import CommitSha
from runtime_agent.manifest import Architecture, Profile


class RepositorySource(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    repository_url: str
    repository_id: int | None = None
    commit: CommitSha | None = None
    manifest_version: str | None = None
    release_tag: str | None = None


class CompatibilityCheck(BaseModel):
    label: str
    status: Literal["passed", "needs_attention", "unverified"]
    detail: str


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
    status: Literal["ready_for_review", "needs_attention", "missing", "unavailable"]
    manifest: ManifestSummary | None = None
    checks: list[CompatibilityCheck]

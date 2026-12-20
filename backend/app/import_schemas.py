from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas import AppInput, Input
from runtime_agent.manifest import Architecture, MAX_MANIFEST_SIZE, Profile

AuthenticationMode = Literal["none", "standalone"]


class GitHubImportInput(Input):
    repository_url: str = Field(min_length=1, max_length=250)
    profile: Profile = "local"


class ManifestImportInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: str = Field(min_length=1, max_length=MAX_MANIFEST_SIZE)
    profile: Profile = "local"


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
    declared_authentication: AuthenticationMode
    runtime_authentication: AuthenticationMode | None


class CompatibilityReport(BaseModel):
    profile: Profile
    status: Literal["ready_for_review", "needs_attention", "missing", "unavailable"]
    manifest: ManifestSummary | None = None
    checks: list[CompatibilityCheck]


class ImportPreview(BaseModel):
    draft: AppInput | None = None
    homepage: str | None = None
    report: CompatibilityReport
    notices: list[str] = Field(default_factory=list)

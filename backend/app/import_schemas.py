from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, UUID4

from app.package_schemas import SourcePreview
from app.schemas import AppInput, Input, Status
from app.source_schemas import CompatibilityReport, RepositorySource
from runtime_agent.manifest import MAX_MANIFEST_SIZE, Profile


class GitHubImportInput(Input):
    repository_url: str = Field(min_length=1, max_length=250)
    profile: Profile = "local"


class ManifestImportInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: str = Field(min_length=1, max_length=MAX_MANIFEST_SIZE)
    profile: Profile = "local"


ImportField = Literal["name", "short_description", "description", "version", "license", "tags", "repository", "download"]


class ImportTarget(BaseModel):
    id: int
    name: str
    status: Status


class ImportPreview(BaseModel):
    draft: AppInput | None = None
    homepage: str | None = None
    report: CompatibilityReport
    notices: list[str] = Field(default_factory=list)
    source: SourcePreview | None = None
    repository: RepositorySource | None = None
    preview_id: UUID4 | None = None
    existing: list[ImportTarget] = Field(default_factory=list)
    linkable: list[ImportTarget] = Field(default_factory=list)


class ApplyImport(Input):
    preview_id: UUID4
    revision: int = Field(ge=1)
    link_repository: bool = False
    track_build: bool = False
    fields: set[ImportField] = Field(default_factory=set, max_length=8)

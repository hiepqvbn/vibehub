from fastapi import APIRouter, Request

from app.api.dependencies import Actor
from app.import_schemas import GitHubImportInput, ImportPreview, ManifestImportInput
from app.services import github, studio_imports

router = APIRouter(prefix="/manage/imports", tags=["Studio imports"])


@router.post("/github")
def preview_github(payload: GitHubImportInput, request: Request, _actor: Actor) -> ImportPreview:
    ref = github.repository_ref(payload.repository_url)
    request.app.state.github_import_limit.reserve_attempt()
    return studio_imports.github_preview(ref, payload.profile)


@router.post("/manifest")
def preview_manifest(payload: ManifestImportInput, _actor: Actor) -> ImportPreview:
    return studio_imports.local_preview(payload.content, payload.profile)

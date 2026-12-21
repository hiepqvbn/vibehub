from fastapi import APIRouter, Request

from app.api.dependencies import Actor, DB
from app.import_schemas import GitHubImportInput, ImportPreview, ManifestImportInput
from app.services import github, studio_imports

router = APIRouter(prefix="/manage/imports", tags=["Studio imports"])


@router.post("/github")
def preview_github(payload: GitHubImportInput, request: Request, actor: Actor, db: DB) -> ImportPreview:
    ref = github.repository_ref(payload.repository_url)
    request.app.state.github_import_limit.reserve_attempt()
    preview = studio_imports.github_preview(ref, payload.profile)
    existing, linkable = studio_imports.targets(db, actor, preview.result)
    return preview.result.model_copy(update={
        "preview_id": request.app.state.import_previews.add(actor, preview),
        "existing": existing, "linkable": linkable,
    })


@router.post("/manifest")
def preview_manifest(payload: ManifestImportInput, request: Request, actor: Actor) -> ImportPreview:
    result = studio_imports.local_preview(payload.content, payload.profile)
    key = request.app.state.import_previews.add(actor, studio_imports.Preview(result))
    return result.model_copy(update={"preview_id": key})

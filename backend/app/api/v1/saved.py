from fastapi import APIRouter, Response

from app.api.dependencies import Actor, DB
from app.schemas import AppCard, BookmarkImport, BookmarkImportResult, Slug
from app.services import saved

router = APIRouter(prefix="/me/saved", tags=["Saved"])


@router.get("")
def list_saved(db: DB, actor: Actor) -> list[AppCard]:
    return saved.list_saved(db, actor)


@router.post("/import")
def import_browser(payload: BookmarkImport, db: DB, actor: Actor) -> BookmarkImportResult:
    return saved.import_browser(db, actor, payload)


@router.put("/{slug}", status_code=204)
def save_app(slug: Slug, db: DB, actor: Actor) -> Response:
    saved.add(db, actor, slug)
    return Response(status_code=204)


@router.delete("/{slug}", status_code=204)
def unsave_app(slug: Slug, db: DB, actor: Actor) -> Response:
    saved.remove(db, actor, slug)
    return Response(status_code=204)

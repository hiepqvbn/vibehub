from fastapi import APIRouter, Request

from app import repositories as repo
from app.api.dependencies import Actor, DB, RuntimeAccess
from app.import_schemas import ApplyImport
from app.package_schemas import ReleaseView, SourcePin
from app.schemas import AppCreate, AppUpdate, ManagedApp, ManagedCard, Transition
from app.services import listings, studio_imports, studio_releases

router = APIRouter(prefix="/manage/apps", tags=["listings"])


@router.get("")
def list_apps(db: DB, actor: Actor, access: RuntimeAccess) -> list[ManagedCard]:
    return listings.list_managed(db, repo.studio_apps(actor), access)


@router.post("", status_code=201)
def create_app(payload: AppCreate, request: Request, db: DB, actor: Actor) -> ManagedApp:
    if payload.source:
        request.app.state.github_import_limit.reserve_attempt()
    preview = request.app.state.import_previews.get(actor, payload.preview_id) if payload.preview_id else None
    return listings.create(db, actor, payload, preview)


@router.get("/{app_id}")
def get_app(app_id: int, db: DB, actor: Actor) -> ManagedApp:
    return listings.managed_detail(repo.require_listing(db, repo.studio_apps(actor), app_id))


@router.put("/{app_id}")
def save_app(app_id: int, payload: AppUpdate, db: DB, actor: Actor) -> ManagedApp:
    return listings.update(db, repo.require_listing(db, repo.studio_apps(actor), app_id), payload)


@router.post("/{app_id}/transition")
def change_status(app_id: int, payload: Transition, db: DB, actor: Actor, access: RuntimeAccess) -> ManagedApp:
    return listings.transition(db, repo.require_listing(db, repo.studio_apps(actor), app_id), payload, access)


@router.put("/{app_id}/package")
def track_package(app_id: int, payload: SourcePin, request: Request, db: DB, actor: Actor) -> ReleaseView:
    app = repo.require_listing(db, repo.studio_apps(actor), app_id)
    request.app.state.github_import_limit.reserve_attempt()
    return studio_releases.set_source(db, app, payload)


@router.post("/{app_id}/import")
def apply_import(app_id: int, payload: ApplyImport, request: Request, db: DB, actor: Actor) -> ManagedApp:
    app = repo.require_listing(db, repo.studio_apps(actor), app_id)
    listings.check_revision(app, payload.revision)
    preview = request.app.state.import_previews.get(actor, payload.preview_id)
    studio_imports.apply(db, app, payload, preview.result)
    return listings.managed_detail(app)


@router.post("/{app_id}/package/refresh")
def refresh_package(app_id: int, request: Request, db: DB, actor: Actor) -> ReleaseView:
    app = repo.require_listing(db, repo.studio_apps(actor), app_id)
    request.app.state.github_import_limit.reserve_attempt()
    return studio_releases.refresh(db, app)

from fastapi import APIRouter

from app import repositories as repo
from app.api.dependencies import Actor, DB
from app.schemas import AppInput, AppUpdate, ManagedApp, ManagedCard, Transition
from app.services import listings

router = APIRouter(prefix="/manage/apps", tags=["listings"])


@router.get("")
def list_apps(db: DB, actor: Actor) -> list[ManagedCard]:
    return listings.list_managed(db, repo.studio_apps(actor))


@router.post("", status_code=201)
def create_app(payload: AppInput, db: DB, actor: Actor) -> ManagedApp:
    return listings.create(db, actor, payload)


@router.get("/{app_id}")
def get_app(app_id: int, db: DB, actor: Actor) -> ManagedApp:
    return listings.managed_detail(repo.require_listing(db, repo.studio_apps(actor), app_id))


@router.put("/{app_id}")
def save_app(app_id: int, payload: AppUpdate, db: DB, actor: Actor) -> ManagedApp:
    return listings.update(db, repo.require_listing(db, repo.studio_apps(actor), app_id), payload)


@router.post("/{app_id}/transition")
def change_status(app_id: int, payload: Transition, db: DB, actor: Actor) -> ManagedApp:
    return listings.transition(db, repo.require_listing(db, repo.studio_apps(actor), app_id), payload)

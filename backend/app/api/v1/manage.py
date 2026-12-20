from fastapi import APIRouter

from app import repositories as repo
from app.api.dependencies import Admin, DB, Publisher
from app.schemas import AppInput, AppUpdate, FeatureInput, ManagedApp, ManagedCard, Transition
from app.services import listings

router = APIRouter(prefix="/manage/apps", tags=["listings"])


@router.get("")
def list_apps(db: DB, actor: Publisher) -> list[ManagedCard]:
    return listings.list_managed(db, actor)


@router.post("", status_code=201)
def create_app(payload: AppInput, db: DB, actor: Publisher) -> ManagedApp:
    return listings.create(db, actor, payload)


@router.get("/{app_id}")
def get_app(app_id: int, db: DB, actor: Publisher) -> ManagedApp:
    return listings.managed_detail(repo.require_managed_app(db, actor, app_id))


@router.put("/{app_id}")
def save_app(app_id: int, payload: AppUpdate, db: DB, actor: Publisher) -> ManagedApp:
    return listings.update(db, actor, repo.require_managed_app(db, actor, app_id), payload)


@router.post("/{app_id}/transition")
def change_status(app_id: int, payload: Transition, db: DB, actor: Publisher) -> ManagedApp:
    return listings.transition(db, actor, repo.require_managed_app(db, actor, app_id), payload)


@router.patch("/{app_id}/featured")
def change_featured(app_id: int, payload: FeatureInput, db: DB, actor: Admin) -> ManagedApp:
    return listings.feature(db, repo.require_managed_app(db, actor, app_id), payload)

from sqlalchemy import delete, select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session

from app import repositories as repo
from app.core.errors import Problem
from app.db.database import utc_now
from app.models import Application, SavedApplication, User
from app.schemas import AppCard, BookmarkImport, BookmarkImportResult
from app.services.catalog import card_fields
from app.services.package_links import associated_applications


def list_saved(db: Session, actor: User) -> list[AppCard]:
    query = repo.published_apps().join(SavedApplication).where(
        SavedApplication.owner_id == actor.id,
    ).order_by(SavedApplication.saved_at.desc(), Application.id.desc())
    supported = associated_applications(db)
    return [AppCard(**card_fields(app, has_package=app.id in supported)) for app in db.scalars(query)]


def insert_bookmarks(db: Session, actor: User, app_ids: list[int]) -> int:
    if not app_ids:
        return 0
    insert = sqlite.insert if db.get_bind().dialect.name == "sqlite" else postgresql.insert
    now = utc_now()
    result = db.execute(insert(SavedApplication).values([
        {"owner_id": actor.id, "application_id": app_id, "saved_at": now} for app_id in app_ids
    ]).on_conflict_do_nothing(index_elements=["owner_id", "application_id"]))
    repo.commit(db)
    return result.rowcount


def add(db: Session, actor: User, slug: str) -> None:
    app_id = db.scalar(select(Application.id).where(repo.is_published(), Application.slug == slug))
    if app_id is None:
        raise Problem(404, "Application not found.")
    insert_bookmarks(db, actor, [app_id])


def remove(db: Session, actor: User, slug: str) -> None:
    db.execute(delete(SavedApplication).where(
        SavedApplication.owner_id == actor.id,
        SavedApplication.application_id == select(Application.id).where(Application.slug == slug).scalar_subquery(),
    ))
    repo.commit(db)


def import_browser(db: Session, actor: User, payload: BookmarkImport) -> BookmarkImportResult:
    if payload.account_id != actor.id:
        raise Problem(409, "Your signed-in account changed. Reload Saved before importing.")
    app_ids = list(db.scalars(
        select(Application.id).where(repo.is_published(), Application.slug.in_(payload.slugs)),
    ))
    return BookmarkImportResult(imported=insert_bookmarks(db, actor, app_ids), available=len(app_ids))

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.core.errors import Problem
from app.core.text import slug_base
from app.models import Application, Category, User


def commit(db: Session, conflict: str = "This record conflicts with an existing record.") -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise Problem(409, conflict) from None
    except StaleDataError:
        db.rollback()
        raise Problem(409, "This record changed. Reload it and try again.") from None


def unique_slug(db: Session, model: type[Application] | type[Category], name: str, fallback: str) -> str:
    base = slug_base(name, fallback)
    candidate = base
    suffix = 2
    while db.scalar(select(model.id).where(model.slug == candidate)) is not None:
        candidate = f"{base}-{suffix}"
        suffix += 1
    return candidate


def category_list(db: Session) -> list[Category]:
    return list(db.scalars(select(Category).order_by(Category.position, Category.name)))


def require_category(db: Session, category_id: int) -> Category:
    category = db.get(Category, category_id)
    if category is None:
        raise Problem(404, "Category not found.")
    return category


def published_apps():
    return select(Application).where(Application.status == "published")


def managed_apps(actor: User):
    statement = select(Application)
    if actor.role != "admin":
        statement = statement.where(Application.creator_id == actor.id)
    return statement


def require_managed_app(db: Session, actor: User, app_id: int) -> Application:
    app = db.scalar(managed_apps(actor).where(Application.id == app_id))
    if app is None:
        raise Problem(404, "Application not found.")
    return app


def user_by_name(db: Session, username: str) -> User | None:
    return db.scalar(select(User).where(User.username == username))

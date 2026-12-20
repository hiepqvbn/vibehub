from sqlalchemy import Select, and_, or_, select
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


def is_published():
    return and_(Application.status == "published", Application.visibility == "catalog")


def published_apps():
    return select(Application).where(is_published())


def studio_apps(actor: User):
    return select(Application).where(Application.creator_id == actor.id)


def moderation_apps():
    return select(Application).where(Application.visibility == "catalog")


def installable_listings(actor: User):
    return select(Application).where(or_(
        is_published(),
        and_(Application.creator_id == actor.id, Application.status != "archived"),
    ))


def require_listing(db: Session, scope: Select[tuple[Application]], app_id: int) -> Application:
    app = db.scalar(scope.where(Application.id == app_id))
    if app is None:
        raise Problem(404, "Application not found.")
    return app


def user_by_name(db: Session, username: str) -> User | None:
    return db.scalar(select(User).where(User.username == username))

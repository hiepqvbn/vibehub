from sqlalchemy import select
from sqlalchemy.orm import Session

from app import repositories as repo
from app.core.errors import Problem
from app.models import Application, Category
from app.schemas import CategoryInput


def save(db: Session, payload: CategoryInput, category_id: int | None = None) -> Category:
    if category_id is None:
        category = Category(slug=repo.unique_slug(db, Category, payload.name, "category"))
        db.add(category)
    else:
        category = repo.require_category(db, category_id)
    for key, value in payload.model_dump().items():
        setattr(category, key, value)
    repo.commit(db, "A category with that name already exists.")
    return category


def remove(db: Session, category_id: int) -> None:
    category = repo.require_category(db, category_id)
    in_use = "Move listings to another category before deleting this category."
    if db.scalar(select(Application.id).where(Application.category_id == category_id).limit(1)) is not None:
        raise Problem(409, in_use)
    db.delete(category)
    repo.commit(db, in_use)

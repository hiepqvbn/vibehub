from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app import repositories as repo
from app.core.errors import Problem
from app.db.database import utc_now
from app.instance_schemas import InstanceCard, InstanceDetail, InstanceInput, LaunchDestination
from app.models import AppInstance, Application, User


def owned(actor: User):
    return select(AppInstance).where(AppInstance.owner_id == actor.id).options(joinedload(AppInstance.application))


def require_instance(db: Session, actor: User, instance_id: int) -> AppInstance:
    instance = db.scalar(owned(actor).where(AppInstance.id == instance_id))
    if instance is None:
        raise Problem(404, "App connection not found.")
    return instance


def catalog_icon(instance: AppInstance) -> dict:
    app = instance.application
    if instance.icon == "catalog" and app is not None and app.status == "published":
        return {"catalog_icon_url": app.icon_url, "catalog_icon": app.category.icon}
    return {}


def detail(instance: AppInstance) -> InstanceDetail:
    return InstanceDetail.model_validate(instance).model_copy(update={
        **catalog_icon(instance),
        "application_slug": instance.application.slug if instance.application is not None else None,
    })


def list_mine(db: Session, actor: User) -> list[InstanceCard]:
    return [
        InstanceCard.model_validate(instance).model_copy(update=catalog_icon(instance))
        for instance in db.scalars(owned(actor).order_by(AppInstance.created_at.desc(), AppInstance.id.desc()))
    ]


def save(db: Session, actor: User, payload: InstanceInput, instance: AppInstance | None = None) -> InstanceDetail:
    if instance is None:
        instance = AppInstance(owner_id=actor.id)
        db.add(instance)
    current_slug = instance.application.slug if instance.application is not None else None
    if payload.application_slug != current_slug:
        app = None
        if payload.application_slug is not None:
            with db.no_autoflush:
                app = db.scalar(repo.published_apps().where(Application.slug == payload.application_slug))
            if app is None:
                raise Problem(404, "Catalog application not found.")
        instance.application = app
    for field, value in payload.model_dump(exclude={"application_slug"}).items():
        setattr(instance, field, value)
    repo.commit(db)
    return detail(instance)


def pin(db: Session, instance: AppInstance, is_pinned: bool) -> InstanceCard:
    instance.is_pinned = is_pinned
    repo.commit(db)
    return InstanceCard.model_validate(instance).model_copy(update=catalog_icon(instance))


def remove(db: Session, instance: AppInstance) -> None:
    db.delete(instance)
    repo.commit(db)


def resolve_launch(db: Session, instance: AppInstance, current_host: str) -> LaunchDestination:
    destination_host = urlsplit(instance.launch_url).hostname or ""
    if destination_host.rstrip(".").lower() == current_host.rstrip(".").lower():
        raise Problem(422, "Use a different hostname or address for this app and VibeHub. "
                      "Browsers can share login cookies between ports on the same hostname.")
    instance.last_opened_at = utc_now()
    repo.commit(db)
    return LaunchDestination(url=instance.launch_url)

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response

from app.api.dependencies import Actor, DB, RuntimeAccess
from app.core.errors import Problem
from app.instance_schemas import (
    InstallInput, InstallOptions, InstallStatusInput, InstanceCard, InstanceDetail, InstanceInput, InstanceName,
    LaunchDestination, PinInput,
)
from app.schemas import Slug
from app.services import instances, managed
from runtime_agent.protocol import Usage

router = APIRouter(prefix="/me/apps", tags=["My Apps"])


@router.get("")
def list_apps(db: DB, actor: Actor, access: RuntimeAccess) -> list[InstanceCard]:
    return managed.list_apps(db, actor, access)


@router.post("", status_code=201)
def create_app(payload: InstanceInput, db: DB, actor: Actor) -> InstanceDetail:
    return instances.save(db, actor, payload)


@router.get("/packages")
def packages(
    db: DB, actor: Actor, access: RuntimeAccess, application_slug: Slug | None = None,
    application_id: Annotated[int | None, Query(gt=0)] = None,
) -> InstallOptions:
    if application_slug is not None and application_id is not None:
        raise Problem(422, "Choose one application.")
    return managed.install_options(db, actor, access, slug=application_slug, listing_id=application_id)


@router.post("/install", status_code=201)
def install(payload: InstallInput, db: DB, actor: Actor, access: RuntimeAccess) -> InstanceDetail:
    return managed.install(db, actor, access, payload)


@router.post("/install/status")
def install_status(payload: InstallStatusInput, db: DB, actor: Actor, access: RuntimeAccess) -> InstanceDetail:
    return managed.install_status(db, actor, access, payload.install_key)


@router.get("/{instance_id}")
def get_app(instance_id: int, db: DB, actor: Actor, access: RuntimeAccess) -> InstanceDetail:
    return managed.detail(access, instances.require_instance(db, actor, instance_id))


@router.put("/{instance_id}")
def edit_app(instance_id: int, payload: InstanceInput, db: DB, actor: Actor) -> InstanceDetail:
    return instances.save(db, actor, payload, instances.require_instance(db, actor, instance_id))


@router.delete("/{instance_id}", status_code=204)
def remove_app(instance_id: int, db: DB, actor: Actor, access: RuntimeAccess) -> Response:
    app = instances.require_instance(db, actor, instance_id)
    if app.runtime_type == "managed_container":
        managed.action(db, access, app, "remove")
    else:
        instances.remove(db, app)
    return Response(status_code=204)


@router.post("/{instance_id}/pin")
def pin_app(instance_id: int, payload: PinInput, db: DB, actor: Actor) -> InstanceCard:
    return instances.pin(db, instances.require_instance(db, actor, instance_id), payload.is_pinned)


@router.patch("/{instance_id}/name")
def rename(instance_id: int, payload: InstanceName, db: DB, actor: Actor) -> InstanceCard:
    return instances.rename_installation(db, instances.require_instance(db, actor, instance_id), payload.display_name)


@router.post("/{instance_id}/open")
def open_app(instance_id: int, db: DB, actor: Actor, access: RuntimeAccess) -> LaunchDestination:
    app = instances.require_instance(db, actor, instance_id)
    if app.runtime_type == "managed_container":
        return managed.open_app(db, access, app)
    return instances.resolve_launch(db, app, access.hostname)


@router.post("/{instance_id}/runtime/{action}")
def lifecycle(
    instance_id: int, action: Literal["start", "stop", "restart", "recreate"],
    db: DB, actor: Actor, access: RuntimeAccess,
) -> InstanceDetail:
    return managed.action(db, access, instances.require_instance(db, actor, instance_id), action)


@router.get("/{instance_id}/usage")
def usage(instance_id: int, db: DB, actor: Actor, access: RuntimeAccess) -> Usage:
    return managed.usage(access, instances.require_instance(db, actor, instance_id))

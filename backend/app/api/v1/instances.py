from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, Response

from app.api.dependencies import Actor, DB
from app.instance_schemas import InstallInput, InstallOptions, InstanceCard, InstanceDetail, InstanceInput, LaunchDestination, PinInput
from app.services import instances, managed
from runtime_agent.protocol import Usage

router = APIRouter(prefix="/me/apps", tags=["My Apps"])


def local_access(request: Request, actor: Actor) -> managed.Access:
    return managed.Access(
        request.app.state.settings, actor.username, request.url.hostname or "",
        request.client.host if request.client else "",
    )


RuntimeAccess = Annotated[managed.Access, Depends(local_access)]


@router.get("")
def list_apps(db: DB, actor: Actor, access: RuntimeAccess) -> list[InstanceCard]:
    return managed.list_apps(db, actor, access)


@router.post("", status_code=201)
def create_app(payload: InstanceInput, db: DB, actor: Actor) -> InstanceDetail:
    return instances.save(db, actor, payload)


@router.get("/packages")
def packages(access: RuntimeAccess) -> InstallOptions:
    return managed.install_options(access)


@router.post("/install", status_code=201)
def install(payload: InstallInput, db: DB, actor: Actor, access: RuntimeAccess) -> InstanceDetail:
    return managed.install(db, actor, access, payload)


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

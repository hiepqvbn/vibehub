from fastapi import APIRouter, Request, Response

from app.api.dependencies import Actor, DB
from app.instance_schemas import InstanceCard, InstanceDetail, InstanceInput, LaunchDestination, PinInput
from app.services import instances

router = APIRouter(prefix="/me/apps", tags=["My Apps"])


@router.get("")
def list_apps(db: DB, actor: Actor) -> list[InstanceCard]:
    return instances.list_mine(db, actor)


@router.post("", status_code=201)
def create_app(payload: InstanceInput, db: DB, actor: Actor) -> InstanceDetail:
    return instances.save(db, actor, payload)


@router.get("/{instance_id}")
def get_app(instance_id: int, db: DB, actor: Actor) -> InstanceDetail:
    return instances.detail(instances.require_instance(db, actor, instance_id))


@router.put("/{instance_id}")
def edit_app(instance_id: int, payload: InstanceInput, db: DB, actor: Actor) -> InstanceDetail:
    return instances.save(db, actor, payload, instances.require_instance(db, actor, instance_id))


@router.delete("/{instance_id}", status_code=204)
def remove_app(instance_id: int, db: DB, actor: Actor) -> Response:
    instances.remove(db, instances.require_instance(db, actor, instance_id))
    return Response(status_code=204)


@router.post("/{instance_id}/pin")
def pin_app(instance_id: int, payload: PinInput, db: DB, actor: Actor) -> InstanceCard:
    return instances.pin(db, instances.require_instance(db, actor, instance_id), payload.is_pinned)


@router.post("/{instance_id}/open")
def open_app(instance_id: int, request: Request, db: DB, actor: Actor) -> LaunchDestination:
    return instances.resolve_launch(db, instances.require_instance(db, actor, instance_id), request.url.hostname or "")

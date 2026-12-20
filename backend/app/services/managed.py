from dataclasses import dataclass
from uuid import UUID, uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import repositories as repo
from app.core.config import Settings
from app.core.errors import Problem
from app.db.database import utc_now
from app.instance_schemas import InstallInput, InstallOptions, InstanceCard, InstanceDetail, LaunchDestination
from app.models import AppInstance, Application, User
from app.services import instances
from runtime_agent.protocol import (
    INSPECT_BATCH, Action, AgentError, Inspect, Lifecycle, LocalAgent, Measure, Packages, Query,
    RuntimeView, Snapshot, Snapshots, Usage,
)


@dataclass(frozen=True)
class Access:
    settings: Settings
    username: str
    hostname: str
    peer: str

    @property
    def operator(self) -> bool:
        return self.username == self.settings.runtime_operator

    @property
    def restriction(self) -> str | None:
        if not self.operator:
            return "Managed apps require the explicitly configured local operator account."
        if self.settings.profile != "local" or self.settings.lan_ip is not None:
            return "Managed apps are available in the loopback-only local catalog."
        if self.hostname != "127.0.0.1" or self.peer != "127.0.0.1":
            return "Open VibeHub at 127.0.0.1 on this Mac to manage apps."
        return None

    def require(self) -> LocalAgent:
        if self.restriction:
            raise Problem(403, self.restriction)
        return LocalAgent(self.settings.runtime_directory)


def install_options(access: Access) -> InstallOptions:
    if not access.operator:
        return InstallOptions()
    if reason := access.restriction:
        return InstallOptions(enabled=True, reason=reason)
    try:
        packages = access.require().call(Query(operation="packages"), Packages)
        return InstallOptions(enabled=True, reason=packages.availability.reason, packages=packages.packages)
    except AgentError as error:
        return InstallOptions(enabled=True, reason=error.detail)


def unavailable(reason: str) -> Snapshot:
    return Snapshot(state="unavailable", desired_state="running", error=reason)


def observe(access: Access, ids: list[UUID]) -> Snapshots:
    if not ids:
        return {}
    if reason := access.restriction:
        return dict.fromkeys(ids, unavailable(reason))
    agent = access.require()
    result = {}
    for offset in range(0, len(ids), INSPECT_BATCH):
        batch = ids[offset:offset + INSPECT_BATCH]
        try:
            result.update(agent.call(Inspect(ids=batch), Snapshots, timeout=40))
        except AgentError as error:
            result.update(dict.fromkeys(batch, unavailable(error.detail)))
    return result


def view(snapshot: Snapshot) -> RuntimeView:
    return RuntimeView.model_validate(snapshot.model_dump(exclude={"port"}))


def list_apps(db: Session, actor: User, access: Access) -> list[InstanceCard]:
    apps = instances.list_mine(db, actor)
    observed = observe(access, [app.runtime_id for app in apps if app.runtime_id is not None])
    cards = []
    retired = False
    for app in apps:
        if app.runtime_id is None:
            cards.append(instances.card(app))
            continue
        snapshot = observed[app.runtime_id]
        if snapshot.state == "removed":
            app.removed_at = utc_now()
            retired = True
        else:
            cards.append(instances.card(app).model_copy(update={"managed": view(snapshot)}))
    if retired:
        repo.commit(db)
    return cards


def detail(access: Access, app: AppInstance) -> InstanceDetail:
    response = instances.detail(app)
    if app.runtime_id is None:
        return response
    snapshot = observe(access, [app.runtime_id])[app.runtime_id]
    if snapshot.state == "removed":
        raise Problem(404, "This installation has been removed.")
    return response.model_copy(update={"managed": view(snapshot)})


def prior_install(db: Session, actor: User, payload: InstallInput) -> AppInstance | None:
    app = db.scalar(instances.owned(actor, include_removed=True).where(AppInstance.install_key == payload.install_key))
    if app is not None and (
        app.package_id != payload.package_id or (payload.display_name and app.display_name != payload.display_name)
    ):
        raise Problem(409, "This installation request already belongs to another installation.")
    if app is not None and app.removed_at is not None:
        raise Problem(409, "This installation was removed. Use Install to create another instance.")
    return app


def install(db: Session, actor: User, access: Access, payload: InstallInput) -> InstanceDetail:
    agent = access.require()
    app = prior_install(db, actor, payload)
    if app is not None:
        # The request may have reached Docker even if the browser timed out.
        return detail(access, app)
    try:
        packages = agent.call(Query(operation="packages"), Packages)
    except AgentError as error:
        raise Problem(error.status, error.detail) from None
    package = next((item for item in packages.packages if item.id == payload.package_id), None)
    if package is None:
        if not packages.availability.available:
            raise Problem(503, packages.availability.reason or "Docker Desktop is unavailable.")
        raise Problem(404, "Choose a locally approved package.")
    if not package.available:
        raise Problem(409 if packages.availability.available else 503, package.reason or "This package is unavailable.")
    listing = (db.scalar(repo.published_apps().where(Application.slug == package.catalog_slug))
               if package.catalog_slug else None)
    app = AppInstance(
        owner_id=actor.id, application=listing, runtime_type="managed_container", runtime_id=uuid4(),
        package_id=package.id, install_key=payload.install_key, installed_version=package.version,
        display_name=payload.display_name or package.name, icon="catalog" if listing else "box",
        color="indigo",
    )
    db.add(app)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = prior_install(db, actor, payload)
        if existing is None:
            raise Problem(409, "The installation could not be saved. Try again.") from None
        return detail(access, existing)
    try:
        result = agent.call(Action(operation="install", instance_id=app.runtime_id, package_id=app.package_id),
                            Snapshot, timeout=110)
    except AgentError as error:
        result = Snapshot(
            state="unavailable" if error.status == 503 else "error", desired_state="running", error=error.detail,
        )
    return instances.detail(app).model_copy(update={"managed": view(result)})


def action(db: Session, access: Access, app: AppInstance, action: Lifecycle) -> InstanceDetail:
    agent = access.require()
    if app.runtime_id is None or app.package_id is None:
        raise Problem(409, "This shortcut is an external app.")
    try:
        snapshot = agent.call(
            Action(operation=action, instance_id=app.runtime_id, package_id=app.package_id), Snapshot, timeout=110,
        )
    except AgentError as error:
        raise Problem(error.status, error.detail) from None
    if snapshot.state == "removed":
        app.removed_at = utc_now()
        repo.commit(db)
    if action == "remove" and snapshot.state != "removed":
        raise Problem(503 if snapshot.state == "unavailable" else 409, snapshot.error or "The app could not be removed.")
    if snapshot.state in {"error", "unavailable"}:
        raise Problem(503 if snapshot.state == "unavailable" else 409, snapshot.error or "The local app is unavailable.")
    return instances.detail(app).model_copy(update={"managed": view(snapshot)})


def open_app(db: Session, access: Access, app: AppInstance) -> LaunchDestination:
    access.require()
    snapshot = observe(access, [app.runtime_id])[app.runtime_id]
    if snapshot.state != "running" or snapshot.port is None:
        raise Problem(
            503 if snapshot.state == "unavailable" else 409,
            snapshot.error or "Start the app and wait for it to be ready.",
        )
    return instances.resolve_launch(db, app, access.hostname, destination=f"http://localhost:{snapshot.port}")


def usage(access: Access, app: AppInstance) -> Usage:
    agent = access.require()
    if app.runtime_id is None:
        raise Problem(404, "Resource usage is available for local installations.")
    try:
        return agent.call(Measure(instance_id=app.runtime_id), Usage, timeout=15)
    except AgentError as error:
        raise Problem(error.status, error.detail) from None

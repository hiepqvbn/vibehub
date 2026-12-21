from dataclasses import dataclass
from uuid import UUID, uuid4

from sqlalchemy import and_, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import repositories as repo
from app.core.config import Settings
from app.core.errors import Problem
from app.db.database import utc_now
from app.instance_schemas import InstallInput, InstallListing, InstallOptions, InstanceCard, InstanceDetail, LaunchDestination
from app.models import AppInstance, Application, User
from app.services import instances, package_links
from runtime_agent.protocol import (
    INSPECT_BATCH, Action, AgentError, Availability, Inspect, Lifecycle, LocalAgent, Measure, Packages, PackageSummary, Query,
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
        return bool(self.username) and self.username == self.settings.runtime_operator

    @property
    def restriction(self) -> str | None:
        if not self.operator:
            return "Managed installation is available to the configured operator on this Mac."
        if self.settings.profile != "local" or self.settings.lan_ip is not None:
            return "Managed apps are available in the loopback-only local catalog."
        if self.hostname != "127.0.0.1" or self.peer != "127.0.0.1":
            return "Open VibeHub at 127.0.0.1 on this Mac to manage apps."
        return None

    def require(self) -> LocalAgent:
        if self.restriction:
            raise Problem(403, self.restriction)
        return LocalAgent(self.settings.runtime_directory)


def runtime_status(access: Access) -> Availability:
    if reason := access.restriction:
        return Availability(available=False, reason=reason)
    try:
        return access.require().call(Query(operation="status"), Availability)
    except AgentError as error:
        return Availability(available=False, reason=error.detail)


def standalone(package: PackageSummary) -> bool:
    return package.catalog_slug is None and not package.staged


def fetch_packages(access: Access) -> Packages:
    return access.require().call(Query(operation="packages"), Packages)


def catalog_packages(db: Session, access: Access | None) -> tuple[set[int], set[int]]:
    if access is None or access.restriction:
        return set(), set()
    try:
        result = fetch_packages(access)
    except AgentError:
        return set(), set()
    targets = package_links.targets(db, result.packages)
    available = {targets[package.id] for package in result.packages if package.available and package.id in targets}
    return set(targets.values()), available


def install_options(
    db: Session, actor: User, access: Access, *, slug: str | None = None, listing_id: int | None = None,
) -> InstallOptions:
    scope = repo.installable_listings(actor)
    listing = None
    if slug is not None or listing_id is not None:
        listing_query = (scope.where(Application.id == listing_id) if listing_id is not None
                         else repo.published_apps().where(Application.slug == slug))
        listing = db.scalar(listing_query)
        if listing is None:
            raise Problem(404, "Application not found.")
        listing_id = listing.id
    identity = InstallListing.model_validate(listing) if listing else None
    if reason := access.restriction:
        return InstallOptions(reason=reason)
    gui_approval = actor.role == "admin" and access.settings.runtime_gui_approval
    try:
        result = fetch_packages(access)
    except AgentError as error:
        return InstallOptions(enabled=True, gui_approval=gui_approval, reason=error.detail, availability=Availability(
            available=False, reason=error.detail,
        ), application=identity, instances=installed_for(db, actor, access, listing_id, []))

    assignments = package_links.targets(db, result.packages)
    if listing:
        packages = [package for package in result.packages if assignments.get(package.id) == listing_id]
    else:
        visible = set(db.scalars(scope.with_only_columns(Application.id).where(
            Application.id.in_(set(assignments.values())),
        ))) if assignments else set()
        packages = [package for package in result.packages if (
            assignments.get(package.id) in visible or (package.id not in assignments and standalone(package))
        )]
    related = installed_for(db, actor, access, listing_id, [package.id for package in packages])
    return InstallOptions(
        enabled=True, gui_approval=gui_approval, reason=result.availability.reason, availability=result.availability,
        approved_packages=len(packages) if listing is None else None, application=identity, packages=packages,
        installable_applications=sorted({assignments[item.id] for item in packages if item.available and item.id in assignments}),
        instances=related,
    )


def installed_for(
    db: Session, actor: User, access: Access, listing_id: int | None, package_ids: list[UUID],
) -> list[InstanceCard]:
    if listing_id is None:
        return []
    # Older installations reserved before publication may only have the package link.
    apps = db.scalars(instances.owned(actor).where(
        AppInstance.runtime_type == "managed_container",
        or_(AppInstance.application_id == listing_id,
            and_(AppInstance.application_id.is_(None), AppInstance.package_id.in_(package_ids))),
    ).order_by(AppInstance.last_opened_at.desc(), AppInstance.id.desc()))
    return observed_cards(db, access, list(apps))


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
    return observed_cards(db, access, instances.list_mine(db, actor))


def observed_cards(db: Session, access: Access, apps: list[AppInstance]) -> list[InstanceCard]:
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
        app.package_id != payload.package_id
        or (payload.application_id is not None and payload.application_id != app.application_id)
        or (payload.display_name and app.initial_install_name != payload.display_name)
    ):
        raise Problem(409, "This installation request already belongs to another installation.")
    if app is not None and app.removed_at is not None:
        raise Problem(409, "This installation was removed. Use Install to create another instance.")
    return app


def install_status(db: Session, actor: User, access: Access, key: UUID) -> InstanceDetail:
    access.require()
    app = db.scalar(instances.owned(actor).where(AppInstance.install_key == key))
    if app is None:
        raise Problem(404, "The installation has not been reserved yet.")
    return detail(access, app)


def install(db: Session, actor: User, access: Access, payload: InstallInput) -> InstanceDetail:
    agent = access.require()
    app = prior_install(db, actor, payload)
    if app is not None:
        # The request may have reached Docker even if the browser timed out.
        return detail(access, app)
    try:
        packages = fetch_packages(access)
    except AgentError as error:
        raise Problem(error.status, error.detail) from None
    package = next((item for item in packages.packages if item.id == payload.package_id), None)
    if package is None:
        if not packages.availability.available:
            raise Problem(503, packages.availability.reason or "Docker Desktop is unavailable.")
        raise Problem(404, "Choose a locally approved package.")
    target = package_links.targets(db, [package]).get(package.id)
    if payload.application_id is not None and payload.application_id != target:
        raise Problem(404, "This package is unavailable for the selected listing.")
    listing = db.scalar(repo.installable_listings(actor).where(Application.id == target)) if target else None
    if listing is None and (target or not standalone(package)):
        raise Problem(404, "Choose a locally approved package.")
    if not package.available:
        raise Problem(409 if packages.availability.available else 503, package.reason or "This package is unavailable.")
    name = payload.display_name or (listing.name if listing else package.name)
    app = AppInstance(
        owner_id=actor.id, application=listing, runtime_type="managed_container", runtime_id=uuid4(),
        package_id=package.id, install_key=payload.install_key, installed_version=package.version,
        display_name=name, initial_install_name=name, icon="catalog" if listing else "box",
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

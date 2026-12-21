from threading import Lock
from time import monotonic, sleep
from uuid import UUID

from .docker_host import (
    DOCKER_ERRORS, PORT_BUSY, Engine, Resources, http_ready, local_engine, measure, operation_error,
    port_is_free, timestamp,
)
from .protocol import (
    Action, AgentError, ApproveCandidate, Availability, Command, Inspect, InspectPackage, Measure, Packages,
    PackageSummary, Query, Snapshot, State,
)
from . import preparation
from .store import Approval, Record, Store, now

NOT_INSTALLED = "Installation has not finished. Choose Start to try again."
NOT_READY = "The app has not passed its readiness check."
NO_BINDING = "Docker has not published the app on its assigned local port."
READINESS_SECONDS = 25
RESERVED_PORTS = {5175, 8800, 8787, 18787, 18788}


class Runtime:
    def __init__(self, store: Store, namespace: str, docker_socket, ports: range, excluded: set[int], *, gui_approval=False):
        self.store = store
        self.namespace = namespace
        self.docker_socket = docker_socket
        self.ports = ports
        self.excluded = RESERVED_PORTS | excluded
        self.mutation = Lock()
        self.pending: tuple[UUID, State] | None = None
        self.gui_approval = gui_approval

    def dispatch(self, command: Command):
        if isinstance(command, Query):
            if command.operation == "status":
                return self.availability()
            if command.operation == "candidates":
                return preparation.list_candidates(self.store, self.gui_approval)
            return self.packages()
        if isinstance(command, Inspect):
            return self.inspect(command.ids)
        if isinstance(command, Measure):
            return self.measure(command.instance_id)
        if isinstance(command, InspectPackage) and command.operation == "inspect_package":
            package = self.require_package(command.id)
            if not package.approved:
                raise AgentError(404, "This package is not locally approved.")
            return preparation.review_package(package)
        if isinstance(command, (InspectPackage, ApproveCandidate)):
            if not self.gui_approval:
                raise AgentError(403, "Package approval in VibeHub is disabled on this Mac.")
            if isinstance(command, InspectPackage):
                return preparation.require(self.store, command.id).review()
            return preparation.approve(self.store, self.docker_socket, command)
        return self.act(command)

    def availability(self) -> Availability:
        try:
            with local_engine(self.docker_socket) as engine:
                return Availability(available=True, architecture=engine.architecture)
        except AgentError as error:
            return Availability(available=False, reason=error.detail)

    def packages(self) -> Packages:
        approved = [record for record in self.store.packages() if record.approved]
        summaries = []
        try:
            with local_engine(self.docker_socket) as engine:
                availability = Availability(available=True, architecture=engine.architecture)
                for package in approved:
                    try:
                        engine.verify_images(package)
                        summaries.append(self.summary(package))
                    except (AgentError, *DOCKER_ERRORS) as error:
                        summaries.append(self.summary(package, operation_error(error).detail))
        except AgentError as error:
            availability = Availability(available=False, reason=error.detail)
            summaries = [self.summary(package, error.detail) for package in approved]
        return Packages(availability=availability, packages=summaries)

    def summary(self, package: Approval, reason: str | None = None) -> PackageSummary:
        app = package.manifest.app
        return PackageSummary(
            id=package.id, app_id=app.id, name=app.name, version=app.version, catalog_slug=package.catalog_slug,
            authentication=package.manifest.local_authentication(package.profile), available=reason is None, reason=reason,
            staged=package.artifact_digest is not None, storage_count=len(package.manifest.storage),
        )

    def require_package(self, id: UUID) -> Approval:
        package = self.store.package(id)
        if package is None:
            raise AgentError(404, "This package is not locally approved.")
        return package

    def resources(self, engine: Engine, record: Record, package: Approval) -> Resources:
        return Resources(engine, self.store, self.namespace, record, package)

    def result(self, record: Record | None, state: State, *, error=None, changed_at=None, health=None, port=None):
        return Snapshot(
            state=state, desired_state=record.desired_state if record else "running",
            state_changed_at=changed_at or (record.updated_at if record else None),
            error=error if error is not None else record.last_error if record else None, health=health, port=port,
        )

    def snapshot(self, resources: Resources) -> Snapshot:
        record = resources.record
        if record.retired:
            return self.result(record, "removed")
        app = resources.container("app")
        if app is None:
            return self.result(record, "error", error=record.last_error or NOT_INSTALLED)
        state = app.attrs["State"]
        if app.status == "restarting":
            return self.result(record, "starting")
        if app.status in {"exited", "created"}:
            return self.result(record, "stopped", changed_at=timestamp(state.get("FinishedAt")))
        if app.status != "running":
            return self.result(record, "error", error="Docker reports that the app cannot run.")
        resources.check_app_network(app)
        resources.check_mounts(app, resources.storage())
        started = timestamp(state.get("StartedAt"))
        relay = resources.container("relay")
        if not relay or relay.status != "running" or not resources.relay_published(relay) or record.port is None:
            return self.result(record, "unhealthy", changed_at=started, error=NO_BINDING, health=False)
        if not http_ready(record.port, resources.package.manifest.http.health_path):
            return self.result(record, "unhealthy", changed_at=started, error=NOT_READY, health=False)
        return self.result(record, "running", changed_at=started, health=True, port=record.port)

    def inspect(self, ids: list[UUID]) -> dict[UUID, Snapshot]:
        results = {}
        active = []
        pending = self.pending
        for id in set(ids):
            record = self.store.record(id)
            if pending and pending[0] == id:
                results[id] = self.result(record, pending[1])
            elif record is None:
                results[id] = self.result(None, "error", error=NOT_INSTALLED)
            elif record.retired:
                results[id] = self.result(record, "removed")
            else:
                active.append(record)
        if active:
            try:
                with local_engine(self.docker_socket) as engine:
                    for record in active:
                        try:
                            package = self.require_package(record.package_id)
                            results[record.id] = self.snapshot(self.resources(engine, record, package))
                        except (AgentError, *DOCKER_ERRORS) as error:
                            results[record.id] = self.failed(record, error)
            except AgentError as error:
                for record in active:
                    results[record.id] = self.failed(record, error)
        return results

    def measure(self, id: UUID):
        record = self.store.record(id)
        if record is None or record.retired:
            raise AgentError(404, "This installation is unavailable.")
        try:
            with local_engine(self.docker_socket) as engine:
                resources = self.resources(engine, record, self.require_package(record.package_id))
                app = resources.container("app")
                if app is None:
                    raise AgentError(409, NOT_INSTALLED)
                return measure(app)
        except DOCKER_ERRORS as error:
            raise operation_error(error) from None

    def failed(self, record: Record, error: Exception, *, save: bool = False) -> Snapshot:
        issue = operation_error(error)
        detail = issue.detail
        if detail == PORT_BUSY and record.port is not None:
            detail = f"The instance’s local port is busy ({record.port}). Free that port on this Mac and try again."
        if save and record.last_error != detail:
            record.last_error = detail
            record.updated_at = now()
            self.store.save(record)
        return self.result(record, "unavailable" if issue.status == 503 else "error", error=detail)

    def act(self, command: Action) -> Snapshot:
        if not self.mutation.acquire(blocking=False):
            raise AgentError(409, "A local app operation is in progress. Try again in a moment.")
        try:
            return self.apply(command)
        finally:
            self.pending = None
            self.mutation.release()

    def apply(self, command: Action) -> Snapshot:
        record = self.store.record(command.instance_id)
        operation = command.operation
        if record and record.package_id != command.package_id:
            raise AgentError(404, "This installation does not match the approved package.")
        if record and operation == "install":
            return self.inspect([record.id])[record.id]
        if record and record.retired:
            if operation == "remove":
                return self.result(record, "removed")
            raise AgentError(409, "This installation has been removed.")
        package = self.require_package(command.package_id)
        if not package.approved and operation not in {"stop", "remove"}:
            raise AgentError(404, "This package is not locally approved.")
        record = record or Record(id=command.instance_id, package_id=command.package_id)
        record.desired_state = {"remove": "removed", "stop": "stopped"}.get(operation, "running")
        record.updated_at = now()
        record.last_error = None
        self.store.save(record)
        phase = {"install": "installing", "remove": "removing", "stop": "stopped"}.get(operation, "starting")
        if operation != "stop":
            self.pending = (record.id, phase)
        try:
            with local_engine(self.docker_socket) as engine:
                resources = self.resources(engine, record, package)
                if operation in {"stop", "remove"}:
                    return self.deactivate(resources, remove=operation == "remove")
                engine.verify_images(package)
                try:
                    self.activate(resources, replace=operation == "recreate", restart=operation == "restart")
                except (AgentError, *DOCKER_ERRORS):
                    resources.cleanup_networks()
                    raise
                self.pending = (record.id, "checking_readiness")
                return self.wait_ready(resources)
        except (AgentError, *DOCKER_ERRORS) as error:
            return self.failed(record, error, save=True)

    def deactivate(self, resources: Resources, *, remove: bool) -> Snapshot:
        record = resources.record
        relay = resources.container("relay")
        app = resources.container("app")
        for container in (relay, app):
            if container is not None:
                self.stop(container)
                if remove:
                    container.remove(v=False)
        if remove:
            for role in ("ingress", "isolated"):
                network = resources.network(role)
                if network is not None:
                    network.remove()
            record.retired = True
            self.store.save(record)
        return self.result(record, "removed" if remove else "stopped")

    def stop(self, container) -> None:
        if container.status in {"running", "restarting", "paused"}:
            container.stop(timeout=4)

    def allocate(self, record: Record) -> None:
        if record.port is not None:
            if record.port not in self.ports or record.port in self.excluded:
                raise AgentError(409, "The assigned local port is outside the runtime’s configured range.")
            if not port_is_free(record.port):
                raise AgentError(409, PORT_BUSY)
            return
        reserved = self.store.reserved_ports(record.id) | self.excluded
        record.port = next((port for port in self.ports if port not in reserved and port_is_free(port)), None)
        if record.port is None:
            raise AgentError(409, "No ports are available in the configured local runtime range.")
        self.store.save(record)

    def activate(self, resources: Resources, *, replace: bool, restart: bool) -> None:
        app = resources.container("app")
        relay = resources.container("relay")
        if app and relay and app.status == relay.status == "running" and not (replace or restart):
            if self.snapshot(resources).state == "running":
                return
        mounts = resources.storage(create=True)
        isolated = resources.network("isolated", create=True)
        ingress = resources.network("ingress", create=True)
        if app:
            resources.check_app_network(app)
            resources.check_mounts(app, mounts)
        if relay:
            self.stop(relay)
            relay.remove(v=False)
        self.allocate(resources.record)
        if app and (replace or restart):
            self.stop(app)
            if replace:
                app.remove(v=False)
                app = None
            else:
                app.reload()
        new_app = app is None
        if new_app:
            app = resources.create_app(mounts)
        self.pending = (resources.record.id, "starting")
        try:
            if app.status != "running":
                app.start()
            app.reload()
            resources.check_app_network(app)
        except (AgentError, *DOCKER_ERRORS):
            if new_app:
                self.discard_stopped(app)
            raise
        relay = resources.create_relay(isolated, ingress, app)
        try:
            relay.start()
        except DOCKER_ERRORS:
            self.discard_stopped(relay)
            raise

    def discard_stopped(self, container) -> None:
        try:
            container.reload()
            if container.status in {"created", "exited"}:
                container.remove(v=False)
        except DOCKER_ERRORS:
            pass

    def wait_ready(self, resources: Resources) -> Snapshot:
        deadline = monotonic() + READINESS_SECONDS
        while True:
            result = self.snapshot(resources)
            if result.state == "running":
                return result
            if result.state in {"stopped", "error"}:
                raise AgentError(409, "The app stopped before it was ready. Try restarting it.")
            if monotonic() >= deadline:
                return result
            sleep(0.4)

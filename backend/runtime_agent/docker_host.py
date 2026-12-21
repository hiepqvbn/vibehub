import asyncio
import re
import socket
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from ipaddress import IPv4Address
from pathlib import Path

import docker
from docker.errors import APIError, DockerException, NotFound
from docker.types import Mount
from requests.exceptions import RequestException

from .manifest import Manifest, ManifestError, Profile
from .protocol import DOCKER_OFFLINE, AgentError, Usage
from .store import NON_ROOT_USER, Approval, Record, Store, now

DOCKER_ERRORS = (DockerException, RequestException)
RELAY = Path(__file__).with_name("loopback_relay.py").read_text()
INTERNAL_OPTIONS = {"com.docker.network.bridge.gateway_mode_ipv4": "isolated"}
INGRESS_OPTIONS = {
    "com.docker.network.bridge.host_binding_ipv4": "127.0.0.1",
    "com.docker.network.bridge.gateway_mode_ipv4": "nat",
}
PORT_BUSY = "The instance’s local port is busy. Free that port on this Mac and try again."
DOCKER_FAILURE = "Docker could not complete the operation. Check Docker Desktop and try again."
OWNERSHIP_ERROR = "A runtime resource does not match this installation. Check it on the Mac before retrying."
STORAGE_MISSING = "Saved storage is missing. Restore the original volume before starting this app."
RELAY_PORT = "8080/tcp"


@contextmanager
def local_engine(socket_path: Path, *, timeout: int = 6) -> Iterator["Engine"]:
    client = None
    try:
        try:
            if not socket_path.is_absolute() or not socket_path.is_socket():
                raise AgentError(503, DOCKER_OFFLINE)
            client = docker.DockerClient(base_url=f"unix://{socket_path}", timeout=timeout)
            info = client.info()
        except DOCKER_ERRORS:
            raise AgentError(503, DOCKER_OFFLINE) from None
        arch = {"aarch64": "arm64", "arm64": "arm64", "x86_64": "amd64", "amd64": "amd64"}.get(info.get("Architecture"))
        version = re.match(r"^(\d+)", info.get("ServerVersion", ""))
        if info.get("OSType") != "linux" or arch is None or version is None or int(version[1]) < 28:
            raise AgentError(503, "The runtime needs Docker Engine 28 or newer with Linux ARM64 or AMD64 containers.")
        yield Engine(client, arch)
    finally:
        if client is not None:
            client.close()


def operation_error(error: Exception) -> AgentError:
    if isinstance(error, AgentError):
        return error
    if isinstance(error, APIError):
        message = str(error.explanation).casefold()
        if "address already in use" in message or "port is already allocated" in message:
            return AgentError(409, PORT_BUSY)
        return AgentError(409, DOCKER_FAILURE)
    return AgentError(503, DOCKER_OFFLINE)


def port_is_free(port: int) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as candidate:
            candidate.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            candidate.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False


async def probe_health(port: int, path: str) -> bool:
    try:
        async with asyncio.timeout(0.8):
            reader, writer = await asyncio.open_connection("127.0.0.1", port, limit=8192)
            try:
                writer.write(f"GET {path} HTTP/1.1\r\nHost: localhost:{port}\r\nConnection: close\r\n\r\n".encode())
                await writer.drain()
                header = await reader.readuntil(b"\r\n\r\n")
                return bool(re.match(rb"HTTP/1\.[01] 2[0-9]{2} [^\r\n]*\r\n", header))
            finally:
                writer.close()
    except (OSError, asyncio.IncompleteReadError, asyncio.LimitOverrunError):
        return False


def http_ready(port: int, path: str) -> bool:
    return asyncio.run(probe_health(port, path))


def timestamp(value: str | None) -> datetime | None:
    if not value or value.startswith("0001-"):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def measure(container) -> Usage:
    if container.status != "running":
        raise AgentError(409, "Start the app to view its resource usage.")
    data = container.stats(stream=False)
    cpu = data.get("cpu_stats", {})
    previous = data.get("precpu_stats", {})
    percent = None
    if "system_cpu_usage" in cpu and "system_cpu_usage" in previous:
        total = cpu["system_cpu_usage"] - previous["system_cpu_usage"]
        delta = cpu["cpu_usage"]["total_usage"] - previous["cpu_usage"]["total_usage"]
        cores = cpu.get("online_cpus") or len(cpu["cpu_usage"].get("percpu_usage", []))
        if total > 0 and delta >= 0 and cores:
            percent = round(100 * cores * delta / total, 2)
    started = timestamp(container.attrs["State"].get("StartedAt"))
    return Usage(
        cpu_percent=percent, memory_bytes=data.get("memory_stats", {}).get("usage"),
        uptime_seconds=max(0, int((now() - started).total_seconds())) if started else None,
    )


class Engine:
    def __init__(self, client, arch):
        self.client = client
        self.architecture = arch

    def image(self, reference: str):
        try:
            image = self.client.images.get(reference)
        except NotFound:
            raise AgentError(409, "An approved image is missing locally. Restore the exact reviewed image and try again.") from None
        if image.attrs["Os"] != "linux" or image.attrs["Architecture"] != self.architecture:
            raise AgentError(409, f"This image must match the local Linux {self.architecture} engine.")
        return image

    def verify_images(self, package: Approval) -> None:
        if self.architecture != package.architecture:
            raise AgentError(409, f"This package needs a Linux {package.architecture} engine.")
        self.image(package.image_id)
        if package.relay_image_id != package.image_id:
            self.image(package.relay_image_id)

    def inspect_application(self, manifest: Manifest, profile: Profile, reference: str):
        manifest.local_authentication(profile)
        if self.architecture not in manifest.package.architectures:
            raise ManifestError(f"The manifest does not support Linux {self.architecture}.")
        image = self.image(reference)
        config = image.attrs["Config"]
        user = config.get("User", "")
        if not re.fullmatch(NON_ROOT_USER, user):
            raise ManifestError("The application image must declare a numeric non-root UID and GID.")
        if profile == "inventory-v03" and user != "10001:10001":
            raise ManifestError("The reviewed Inventory profile requires UID and GID 10001.")
        if set(config.get("Volumes") or {}) - {volume.path for volume in manifest.storage}:
            raise ManifestError("The image declares volumes outside the approved storage paths.")
        if f"{manifest.http.internal_port}/tcp" not in (config.get("ExposedPorts") or {}):
            raise ManifestError("The image must expose the manifest’s internal TCP port.")
        environment = dict(entry.split("=", 1) for entry in config.get("Env") or [] if "=" in entry)
        for variable in manifest.configuration:
            if variable.required and (variable.secret or not environment.get(variable.key)):
                raise ManifestError(f"{variable.key} requires configuration this local runtime cannot supply.")
        for volume in manifest.storage:
            if volume.config_key and environment.get(volume.config_key) != volume.path:
                raise ManifestError(f"The image default for {volume.config_key} must match its storage path.")
        return image

    def approve(
        self, manifest: Manifest, profile: Profile, reference: str, relay_reference: str, catalog_slug: str | None,
        *, artifact_digest: str | None = None,
    ) -> Approval:
        from uuid import uuid4

        image = self.inspect_application(manifest, profile, reference)
        relay = self.image(relay_reference)
        if relay.attrs["Config"].get("Volumes"):
            raise ManifestError("The relay base image must have no declared volumes.")
        return Approval(
            id=uuid4(), manifest=manifest, profile=profile, architecture=self.architecture,
            image_id=image.id, relay_image_id=relay.id, user=image.attrs["Config"]["User"], catalog_slug=catalog_slug,
            artifact_digest=artifact_digest,
        )


class Resources:
    def __init__(self, engine: Engine, store: Store, namespace: str, record: Record, package: Approval):
        self.client = engine.client
        self.store = store
        self.record = record
        self.package = package
        self.prefix = f"vh04-{namespace[:8]}-{record.id.hex}"
        self.identity = {"io.vibehub.runtime": namespace, "io.vibehub.instance": record.id.hex}
        self.new_networks = []

    def name(self, role: str) -> str:
        return f"{self.prefix}-{role}"

    def labels(self, role: str) -> dict:
        return {**self.identity, "io.vibehub.role": role}

    def verify(self, labels: dict | None, role: str) -> None:
        if any((labels or {}).get(key) != value for key, value in self.labels(role).items()):
            raise AgentError(409, OWNERSHIP_ERROR)

    def container(self, role: str):
        stored_id = self.record.relay_id if role == "relay" else self.record.container_id
        try:
            container = self.client.containers.get(stored_id or self.name(role))
        except NotFound:
            if not stored_id:
                return None
            try:
                container = self.client.containers.get(self.name(role))
            except NotFound:
                return None
        self.verify(container.labels, role)
        expected_image = self.package.relay_image_id if role == "relay" else self.package.image_id
        if (container.name != self.name(role) or (stored_id and container.id != stored_id)
                or container.attrs.get("Image") != expected_image):
            raise AgentError(409, OWNERSHIP_ERROR)
        return container

    def network(self, role: str, *, create: bool = False):
        internal = role == "isolated"
        options = INTERNAL_OPTIONS if internal else INGRESS_OPTIONS
        try:
            network = self.client.networks.get(self.name(role))
        except NotFound:
            if not create:
                return None
            network = self.client.networks.create(
                self.name(role), driver="bridge", internal=internal, enable_ipv6=False,
                options=options, labels=self.labels(role),
            )
            self.new_networks.append(network)
            network.reload()
        self.verify(network.attrs["Labels"], role)
        if (
            network.attrs["Driver"] != "bridge" or network.attrs["Internal"] != internal
            or network.attrs["EnableIPv6"] or any(network.attrs["Options"].get(k) != v for k, v in options.items())
        ):
            raise AgentError(409, OWNERSHIP_ERROR)
        return network

    def storage(self, *, create: bool = False) -> list[Mount]:
        mounts = []
        for volume in self.package.manifest.storage:
            role = "vol-" + volume.name
            try:
                store = self.client.volumes.get(self.name(role))
            except NotFound:
                if self.record.storage_ready or not create:
                    raise AgentError(409, STORAGE_MISSING) from None
                store = self.client.volumes.create(self.name(role), driver="local", labels=self.labels(role))
            self.verify(store.attrs["Labels"], role)
            if store.attrs["Driver"] != "local" or store.attrs.get("Options"):
                raise AgentError(409, OWNERSHIP_ERROR)
            mounts.append(Mount(target=volume.path, source=store.name, type="volume"))
        if not self.record.storage_ready and create:
            self.record.storage_ready = True
            self.store.save(self.record)
        return mounts

    def common_options(self, role: str, *, relay: bool) -> dict:
        return {
            "name": self.name(role), "labels": self.labels(role), "cap_drop": ["ALL"],
            "security_opt": ["no-new-privileges:true"], "read_only": True,
            "mem_limit": "64m" if relay else "512m", "memswap_limit": "64m" if relay else "512m",
            "nano_cpus": 250_000_000 if relay else 1_000_000_000, "pids_limit": 32 if relay else 128,
            "restart_policy": {"Name": "no"}, "log_config": {"type": "none"},
            "healthcheck": {"test": ["NONE"]},
        }

    def create_app(self, mounts: list[Mount]):
        self.record.container_id = None
        self.store.save(self.record)
        app = self.client.containers.create(
            self.package.image_id, **self.common_options("app", relay=False),
            network=self.name("isolated"), mounts=mounts, user=self.package.user,
            dns=["127.0.0.1"], tmpfs={"/tmp": "rw,nosuid,nodev,noexec,size=64m,mode=1777"},
        )
        self.record.container_id = app.id
        self.store.save(self.record)
        return app

    def create_relay(self, isolated, ingress, app):
        self.record.relay_id = None
        self.store.save(self.record)
        gateway = str(IPv4Address(ingress.attrs["IPAM"]["Config"][0]["Gateway"]))
        address = app.attrs["NetworkSettings"]["Networks"][isolated.name]["IPAddress"]
        if not address:
            raise AgentError(409, "The app stopped before it was ready. Try restarting it.")
        app_ip = str(IPv4Address(address))
        endpoint = self.client.api.create_endpoint_config
        relay = self.client.containers.create(
            self.package.relay_image_id, **self.common_options("relay", relay=True), user="10001:10001",
            entrypoint=["/usr/local/bin/python", "-I", "-B", "-c", RELAY],
            command=[gateway, app_ip, str(self.package.manifest.http.internal_port)],
            network=ingress.name, networking_config={ingress.name: endpoint(), isolated.name: endpoint()},
            ports={RELAY_PORT: ("127.0.0.1", self.record.port)},
            sysctls={"net.ipv4.ip_forward": "0"},
        )
        self.record.relay_id = relay.id
        self.store.save(self.record)
        return relay

    def check_app_network(self, app) -> None:
        if (
            self.network("isolated") is None
            or set(app.attrs["NetworkSettings"]["Networks"]) != {self.name("isolated")}
            or app.attrs["HostConfig"].get("PortBindings")
        ):
            raise AgentError(409, OWNERSHIP_ERROR)

    def check_mounts(self, app, mounts: list[Mount]) -> None:
        actual = {(item["Type"], item.get("Name"), item["Destination"]) for item in app.attrs["Mounts"]}
        # Docker lists the read-only root's /tmp scratch space separately from named volumes.
        actual.discard(("tmpfs", None, "/tmp"))
        if actual != {(mount["Type"], mount["Source"], mount["Target"]) for mount in mounts}:
            raise AgentError(409, OWNERSHIP_ERROR)

    def relay_published(self, relay) -> bool:
        # HostConfig alone reports a requested binding even if Docker never publishes it.
        if (
            self.network("ingress") is None
            or set(relay.attrs["NetworkSettings"]["Networks"]) != {self.name("isolated"), self.name("ingress")}
            or relay.attrs["HostConfig"].get("Sysctls", {}).get("net.ipv4.ip_forward") != "0"
        ):
            raise AgentError(409, OWNERSHIP_ERROR)
        ports = {key: value for key, value in (relay.attrs["NetworkSettings"]["Ports"] or {}).items() if value}
        return ports == {RELAY_PORT: [{"HostIp": "127.0.0.1", "HostPort": str(self.record.port)}]}

    def cleanup_networks(self) -> None:
        for network in self.new_networks:
            try:
                network.remove()  # Docker refuses deletion while endpoints are attached.
            except DOCKER_ERRORS:
                pass

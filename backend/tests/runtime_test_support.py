"""Opt-in Docker integration helpers for fresh, labeled test resources."""

import os
from contextlib import contextmanager
from pathlib import Path
from threading import Thread

from runtime_agent.docker_host import local_engine
from runtime_agent.manifest import load_manifest
from runtime_agent.runtime import Runtime
from runtime_agent.server import AgentServer
from runtime_agent.store import Store

ROOT = Path(__file__).resolve().parents[2]


class TestRuntime:
    __test__ = False

    def __init__(self, settings, ports: range):
        self.settings = settings
        self.ports = ports
        self.store = Store(settings.runtime_directory)
        with self.store.lock("agent"):
            self.namespace, self.token = self.store.identity()
        self.filters = {"label": [f"io.vibehub.runtime={self.namespace}"]}

    def engine(self):
        return local_engine(self.settings.runtime_docker_socket)

    @contextmanager
    def running(self, *, offline: bool = False):
        docker_socket = Path("/nonexistent-vibehub-test-docker.sock") if offline else self.settings.runtime_docker_socket
        runtime = Runtime(self.store, self.namespace, docker_socket, self.ports, set(),
                          gui_approval=self.settings.runtime_gui_approval)
        socket_path = self.store.directory / "agent.sock"
        with self.store.lock("agent"), AgentServer(runtime, self.token, socket_path) as server:
            socket_path.chmod(0o600)
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                yield runtime
            finally:
                server.shutdown()
                thread.join(timeout=8)
                socket_path.unlink(missing_ok=True)

    def clean(self):
        # The namespace was generated inside this test's temporary directory.
        with self.engine() as engine:
            for container in engine.client.containers.list(all=True, filters=self.filters):
                container.remove(force=True, v=False)
            for network in engine.client.networks.list(filters=self.filters):
                network.remove()
            for volume in engine.client.volumes.list(filters=self.filters):
                volume.remove()


class InventoryRuntime(TestRuntime):
    def __init__(self, settings, image: str, ports: range):
        super().__init__(settings, ports)
        checkout_manifest = ROOT.parent / "inventory_man" / "vibehub.yaml"
        fallback = Path(__file__).parent / "fixtures" / "inventory-v03.yaml"
        manifest_path = Path(os.environ.get(
            "VIBEHUB_TEST_INVENTORY_MANIFEST", checkout_manifest if checkout_manifest.is_file() else fallback,
        ))
        with self.engine() as engine:
            self.package = self.store.register(engine.approve(
                load_manifest(manifest_path), "inventory-v03", image, image, "inventory",
            ))

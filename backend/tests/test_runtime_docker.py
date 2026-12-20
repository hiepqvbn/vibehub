import os
import socket
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import pytest

IMAGE = os.environ.get("VIBEHUB_TEST_IMAGE")
pytestmark = pytest.mark.skipif(not IMAGE, reason="Run make test-runtime with a reviewed local Inventory image.")
APPS = "/api/v1/me/apps"


def test_real_inventory_instances_have_independent_persistent_storage(settings):
    import requests
    from pydantic import SecretStr
    from sqlalchemy import select

    from app.db.database import engine_for, session_factory
    from app.main import create_app
    from app.models import AppInstance
    from runtime_agent.docker_host import Resources
    from runtime_agent.protocol import Action, Inspect, LocalAgent, Snapshots
    from runtime_agent.store import Record

    from conftest import sign_in
    from runtime_test_support import InventoryRuntime
    from test_managed_api import loopback_client

    def inventory_containers(engine):
        return {
            container.id: (container.attrs["State"]["StartedAt"], container.attrs["State"]["Status"],
                           container.attrs["Mounts"])
            for container in engine.client.containers.list(all=True)
            if container.name.startswith("inventory-vibehub-test-")
        }

    with TemporaryDirectory(prefix="vh04-api-", dir="/tmp") as directory:
        local = settings.model_copy(update={
            "data_dir": Path(directory), "database_url": SecretStr(str(settings.db_url)), "runtime_operator": "admin",
        })
        runtime = InventoryRuntime(local, IMAGE, range(19800, 19840))
        agent = LocalAgent(local.runtime_directory)
        with runtime.engine() as docker:
            before = inventory_containers(docker)
        try:
            with requests.Session() as inventory, loopback_client(create_app(local)) as client:
                inventory.trust_env = False
                sign_in(client)

                def install(payload):
                    response = client.post(f"{APPS}/install", json=payload)
                    assert response.status_code == 201, response.text
                    result = response.json()
                    assert result["managed"]["state"] == "running", result
                    return f"{APPS}/{result['id']}"

                def launch(path):
                    response = client.post(path + "/open")
                    assert response.status_code == 200, response.text
                    return response.json()["url"]

                def change(path, action, state):
                    response = client.post(f"{path}/runtime/{action}")
                    assert response.status_code == 200, response.text
                    assert response.json()["managed"]["state"] == state

                def get_items(url):
                    response = inventory.get(url + "/api/items", timeout=5)
                    response.raise_for_status()
                    return response.json()

                key = {"package_id": str(runtime.package.id), "install_key": str(uuid4()), "display_name": "Fictional A"}
                with runtime.running() as running:
                    left = install(key)
                    assert install(key) == left
                    right = install({**key, "install_key": str(uuid4()), "display_name": "Fictional B"})
                    assert left != right
                    left_url, right_url = launch(left), launch(right)
                    assert left_url != right_url
                    assert get_items(left_url) == get_items(right_url) == []
                    item = inventory.post(left_url + "/api/items", timeout=5, json={
                        "name": "Fictional green desk lamp", "category": "Home & kitchen", "purpose": "Life",
                    })
                    assert item.status_code == 201, item.text
                    item_id = item.json()["id"]
                    assert get_items(right_url) == []

                    engine = engine_for(local)
                    with session_factory(engine)() as db:
                        installed = list(db.scalars(select(AppInstance).order_by(AppInstance.id)))
                        ids = [app.runtime_id for app in installed]
                    engine.dispose()
                    assert len(ids) == 2
                    with runtime.engine() as docker:
                        first = running.resources(docker, runtime.store.record(ids[0]), runtime.package)
                        second = running.resources(docker, runtime.store.record(ids[1]), runtime.package)
                        a, b = first.container("app"), second.container("app")
                        original_container = a.id
                        a_volume, b_volume = a.attrs["Mounts"][0]["Name"], b.attrs["Mounts"][0]["Name"]
                        assert a_volume != b_volume
                        assert a.attrs["Config"]["User"] == "10001:10001"
                        assert set(a.attrs["NetworkSettings"]["Networks"]) == {first.name("isolated")}
                        assert first.network("isolated").attrs["Internal"]
                        assert not any((a.attrs["NetworkSettings"]["Ports"] or {}).values())
                        assert first.relay_published(first.container("relay"))
                        probe = a.exec_run(["python", "-c", (
                            "import errno,socket; "
                            "sock=socket.socket(); sock.settimeout(2); "
                            "assert sock.connect_ex(('192.0.2.1',443)) == errno.ENETUNREACH"
                        )])
                        assert probe.exit_code == 0, probe.output

                        collision = uuid4()
                        unrelated = docker.client.containers.create(
                            runtime.package.image_id, name=Resources(
                                docker, runtime.store, runtime.namespace,
                                Record(id=collision, package_id=runtime.package.id), runtime.package,
                            ).name("app"), network_mode="none",
                        )
                        try:
                            result = running.act(Action(
                                operation="install", instance_id=collision, package_id=runtime.package.id,
                            ))
                            assert result.state == "error" and "does not match" in result.error
                            unrelated.reload()
                            assert unrelated.status == "created"
                        finally:
                            unrelated.remove(v=False)

                    usage = client.get(left + "/usage")
                    assert usage.status_code == 200 and usage.json()["memory_bytes"] > 0 and usage.json()["uptime_seconds"] >= 0
                    change(left, "stop", "stopped")
                    assert client.post(left + "/open").status_code == 409
                    with socket.socket() as busy:
                        busy.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                        busy.bind(("127.0.0.1", int(left_url.rsplit(":", 1)[1])))
                        busy.listen()
                        conflict = client.post(left + "/runtime/start")
                        assert conflict.status_code == 409 and "local port is busy" in conflict.text
                    change(left, "start", "running")
                    change(left, "restart", "running")
                    assert get_items(left_url)[0]["id"] == item_id
                    with runtime.engine() as docker:
                        first = running.resources(docker, runtime.store.record(ids[0]), runtime.package)
                        first.container("relay").stop(timeout=2)
                    assert client.get(left).json()["managed"]["state"] == "unhealthy"
                    change(left, "restart", "running")
                    change(left, "recreate", "running")
                    assert get_items(left_url)[0]["id"] == item_id
                    with runtime.engine() as docker:
                        first = running.resources(docker, runtime.store.record(ids[0]), runtime.package)
                        app = first.container("app")
                        assert app.id != original_container and app.attrs["Mounts"][0]["Name"] == a_volume
                        app.stop(timeout=4)
                        assert client.get(left).json()["managed"]["state"] == "stopped"
                        app.remove(v=False)
                    assert client.get(left).json()["managed"]["state"] == "error"
                    change(left, "start", "running")
                    assert get_items(left_url)[0]["id"] == item_id

                assert client.get(left).json()["managed"]["state"] == "unavailable"
                with runtime.running(offline=True):
                    status = client.get(left).json()["managed"]
                    assert status["state"] == "unavailable" and "Docker Desktop" in status["error"]
                    assert client.post(left + "/runtime/stop").status_code == 503
                with runtime.running(), loopback_client(create_app(local)) as reconnected:
                    reconnected.cookies.update(client.cookies)
                    # Both services reconnect through durable state, with the same login session.
                    assert reconnected.get(left).json()["managed"]["state"] == "running"
                    snapshots = agent.call(Inspect(ids=ids), Snapshots)
                    assert all(state.state == "running" for state in snapshots.values())
                    assert get_items(launch(left))[0]["id"] == item_id
                    assert get_items(launch(right)) == []
                    assert reconnected.delete(left).status_code == 204
                    assert reconnected.get(left).status_code == 404
                    assert reconnected.post(f"{APPS}/install", json=key).status_code == 409
                    with runtime.engine() as docker:
                        assert docker.client.volumes.get(a_volume).name == a_volume
                        assert inventory_containers(docker) == before
        finally:
            runtime.clean()

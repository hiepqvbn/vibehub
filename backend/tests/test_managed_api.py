from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from fastapi.testclient import TestClient

from app import repositories as repo
from app.db.database import engine_for, session_factory
from app.main import create_app
from app.schemas import AccountInput
from app.services.accounts import stage_account
from runtime_agent.protocol import Action, Availability, Inspect, LocalAgent, Packages, PackageSummary, Snapshot

from conftest import BASE_URL, TEST_PASSWORD, add, sign_in, transition

APPS = "/api/v1/me/apps"


def loopback_client(app, origin=BASE_URL, peer="127.0.0.1"):
    return TestClient(app, base_url=origin, client=(peer, 49160), headers={"X-VibeHub-Request": "1", "Origin": origin})


def add_account(settings, username, role):
    engine = engine_for(settings)
    try:
        with session_factory(engine)() as db:
            stage_account(db, AccountInput(
                username=username, display_name=username, password=TEST_PASSWORD,
            ), role)
            repo.commit(db)
    finally:
        engine.dispose()


def approved_package(**updates):
    return PackageSummary(
        id=uuid4(), app_id="local.hiepqvbn.inventory", name="Inventory", version="1.2.0",
        authentication="none", available=True,
    ).model_copy(update=updates)


def test_only_configured_operator_on_the_mac_can_install(settings, monkeypatch):
    local = settings.model_copy(update={"runtime_operator": "admin"})
    for role in ("user", "admin"):
        add_account(local, "another-" + role, role)
    package = approved_package()
    calls = []

    def call(_self, command, _model, **_kwargs):
        calls.append(command)
        if isinstance(command, Action):
            return Snapshot(state="running", desired_state="running", health=True, port=19023)
        if isinstance(command, Inspect):
            return dict.fromkeys(command.ids, Snapshot(state="running", desired_state="running", health=True, port=19023))
        return Packages(availability=Availability(available=True), packages=[package])

    monkeypatch.setattr(LocalAgent, "call", call)
    payload = {"package_id": str(package.id), "install_key": str(uuid4()), "display_name": "First installation"}
    app = create_app(local)
    with loopback_client(app) as operator:
        assert operator.get(f"{APPS}/packages").status_code == 401
        sign_in(operator)
        denied = operator.post(f"{APPS}/install", json={**payload, "package_id": str(uuid4())})
        assert denied.status_code == 404
        assert operator.post(f"{APPS}/install", json={**payload, "image": "arbitrary"}).status_code == 422
        assert not any(isinstance(command, Action) for command in calls)
        created = operator.post(f"{APPS}/install", json=payload)
        assert created.status_code == 201, created.text
        assert "19023" not in created.text
        assert "runtime_id" not in created.text
        path = f"{APPS}/{created.json()['id']}"
        assert operator.post(f"{path}/open").json() == {"url": "http://localhost:19023"}
        assert operator.post(f"{path}/pin", json={"is_pinned": True}).json()["is_pinned"]
        assert operator.patch(f"{path}/name", json={"display_name": "Renamed installation"}).status_code == 200
        retry = operator.post(f"{APPS}/install", json=payload).json()
        assert retry["id"] == created.json()["id"] and retry["display_name"] == "Renamed installation"

    for username in ("another-user", "another-admin"):
        with loopback_client(app) as outsider:
            sign_in(outsider, username)
            assert not outsider.get(f"{APPS}/packages").json()["enabled"]
            assert outsider.post(f"{APPS}/install", json=payload).status_code == 403
            assert outsider.get(APPS).json() == []
            for method, suffix in (
                ("GET", ""), ("DELETE", ""), ("POST", "/open"), ("POST", "/runtime/start"), ("GET", "/usage"),
            ):
                assert outsider.request(method, path + suffix).status_code == 404

    for blocked, origin, peer in (
        (local, "http://localhost:5175", "127.0.0.1"),
        (local, BASE_URL, "192.168.1.30"),
        (local.model_copy(update={"lan_ip": "192.168.1.20"}), BASE_URL, "127.0.0.1"),
    ):
        with loopback_client(create_app(blocked), origin, peer) as operator:
            sign_in(operator)
            assert operator.post(f"{APPS}/install", json=payload).status_code == 403
            assert operator.post(f"{path}/open").status_code == 403
            assert operator.get(path).json()["managed"]["state"] == "unavailable"


def test_parallel_install_requests_share_one_reservation(settings, monkeypatch):
    local = settings.model_copy(update={"runtime_operator": "admin"})
    package = approved_package()
    selected = Barrier(2)
    operations = []

    def call(_self, command, _model, **_kwargs):
        if isinstance(command, Action):
            operations.append(command)
            return Snapshot(state="running", desired_state="running", health=True, port=19023)
        if isinstance(command, Inspect):
            return dict.fromkeys(command.ids, Snapshot(state="installing", desired_state="running"))
        selected.wait(timeout=10)
        return Packages(availability=Availability(available=True), packages=[package])

    monkeypatch.setattr(LocalAgent, "call", call)
    payload = {"package_id": str(package.id), "install_key": str(uuid4()), "display_name": "Sample Inventory"}
    app = create_app(local)
    with loopback_client(app) as first, loopback_client(app) as second, ThreadPoolExecutor(2) as executor:
        sign_in(first)
        sign_in(second)
        results = list(executor.map(lambda client: client.post(f"{APPS}/install", json=payload), (first, second)))
        assert [result.status_code for result in results] == [201, 201]
        assert results[0].json()["id"] == results[1].json()["id"]
        assert len(operations) == 1
        assert len(first.get(APPS).json()) == 1


def test_missing_agent_does_not_prevent_external_launch(settings):
    local = settings.model_copy(update={"runtime_operator": "admin"})
    with loopback_client(create_app(local)) as client:
        sign_in(client)
        options = client.get(f"{APPS}/packages").json()
        assert options["enabled"] and options["packages"] == [] and "agent is unavailable" in options["reason"]
        assert client.post(f"{APPS}/install", json={
            "package_id": str(uuid4()), "install_key": str(uuid4()),
        }).status_code == 503
        created = client.post(APPS, json={"display_name": "Books", "launch_url": "http://localhost:9990"}).json()
        assert client.post(f"{APPS}/{created['id']}/open").json() == {"url": "http://localhost:9990/"}


def test_operator_can_install_their_private_studio_listing(settings, monkeypatch):
    local = settings.model_copy(update={"runtime_operator": "local-viber"})
    add_account(local, "local-viber", "user")
    app = create_app(local)
    with loopback_client(app) as operator, loopback_client(app) as admin:
        sign_in(operator, "local-viber")
        sign_in(admin)
        own = add(operator, {"name": "Private hosted app"})
        other = add(admin, {"name": "Another private draft"})
        packages = [
            approved_package(catalog_slug=own["slug"]), approved_package(catalog_slug=other["slug"]),
            approved_package(catalog_slug="missing-listing"), approved_package(),
        ]

        def call(_self, command, _model, **_kwargs):
            running = Snapshot(state="running", desired_state="running", health=True, port=19023)
            if isinstance(command, Action):
                return running
            if isinstance(command, Inspect):
                return dict.fromkeys(command.ids, running)
            return Packages(availability=Availability(available=True), packages=packages)

        monkeypatch.setattr(LocalAgent, "call", call)
        options = f"{APPS}/packages"
        scoped = {"application_id": own["id"]}
        assert operator.get(f"/api/v1/apps/{own['slug']}").status_code == 404
        assert admin.get(f"/api/v1/admin/apps/{own['id']}").status_code == 404
        assert admin.get(options, params=scoped).status_code == 404
        assert operator.get(options, params={"application_id": other["id"]}).status_code == 404
        assert operator.get(options, params={"application_slug": own["slug"]}).status_code == 404
        assert [item["catalog_slug"] for item in operator.get(options).json()["packages"]] == [own["slug"], None]
        for hidden in packages[1:3]:
            assert operator.post(f"{APPS}/install", json={
                "package_id": str(hidden.id), "install_key": str(uuid4()),
            }).status_code == 404
        assert len(operator.get(options, params=scoped).json()["packages"]) == 1
        installed = operator.post(f"{APPS}/install", json={
            "package_id": str(packages[0].id), "install_key": str(uuid4()), "display_name": "Private instance",
        })
        assert installed.status_code == 201
        result = installed.json()
        assert result["application_slug"] == own["slug"]
        assert operator.get(options, params=scoped).json()["instances"][0]["id"] == result["id"]
        assert admin.get(f"{APPS}/{result['id']}").status_code == 404
        transition(operator, own, "archive")
        assert operator.get(options, params=scoped).status_code == 404
        assert operator.get(f"{APPS}/{result['id']}").json()["managed"]["state"] == "running"

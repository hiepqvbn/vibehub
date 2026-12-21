from uuid import uuid4

from app.main import create_app
from conftest import add, publish, sign_in
from runtime_agent.protocol import Action, AgentError, Availability, Inspect, LocalAgent, Packages, Snapshot
from test_managed_api import APPS, add_account, approved_package, loopback_client
from test_studio_imports import (
    API_PATH, APP_API, COMMIT, COMMIT_PATH, IMPORTS, MANIFEST_PATH, METADATA, RELEASE_PATH, REPOSITORY_URL,
    VALID_MANIFEST, mock_github,
)


def test_owner_updates_import_and_preserves_package_and_installation(settings, listing, monkeypatch):
    local = settings.model_copy(update={"runtime_operator": "admin"})
    add_account(local, "another-viber", "user")
    package = approved_package()
    ready = Snapshot(state="running", desired_state="running", health=True, port=19023)

    def agent(_self, command, _response, **_kwargs):
        if isinstance(command, Inspect):
            return dict.fromkeys(command.ids, ready)
        if isinstance(command, Action):
            return ready
        return Packages(availability=Availability(available=True), packages=[package])

    monkeypatch.setattr(LocalAgent, "call", agent)
    responses = {
        API_PATH: METADATA, COMMIT_PATH: COMMIT.encode(), MANIFEST_PATH: VALID_MANIFEST.encode(),
        RELEASE_PATH: {"html_url": f"{REPOSITORY_URL}/releases/tag/v5", "tag_name": "v5"},
    }
    mock_github(monkeypatch, responses)
    app = create_app(local)
    with loopback_client(app) as admin, loopback_client(app) as other, loopback_client(app) as guest:
        sign_in(admin)
        sign_in(other, "another-viber")
        original = add(admin, {**listing, "name": "Desk Notes", "links": {"repository": REPOSITORY_URL}})
        collision = add(admin, {"name": "Desk Notes"})
        hidden = add(other, {"name": "Another owner's notes", "links": {"repository": REPOSITORY_URL}})
        associate = f"/api/v1/admin/packages/{package.id}/application"
        installed = f"{APPS}/packages"
        assert admin.get(installed, params={"application_id": collision["id"]}).json()["packages"] == []
        assert admin.put(associate, json={"application_id": hidden["id"], "confirmed": True}).status_code == 404
        assert admin.put(associate, json={"application_id": original["id"], "confirmed": False}).status_code == 422
        assert admin.put(associate, json={"application_id": original["id"], "confirmed": True}).status_code == 200
        assert admin.put(associate, json={"application_id": collision["id"], "confirmed": True}).status_code == 409
        assert admin.post(f"{APPS}/install", json={
            "package_id": str(package.id), "application_id": collision["id"], "install_key": str(uuid4()),
        }).status_code == 404
        copy = admin.post(f"{APPS}/install", json={
            "package_id": str(package.id), "application_id": original["id"], "install_key": str(uuid4()),
        })
        assert copy.status_code == 201, copy.text

        preview = admin.post(f"{IMPORTS}/github", json={"repository_url": REPOSITORY_URL.upper() + ".GIT/"}).json()
        assert [target["id"] for target in preview["existing"]] == [original["id"]]
        assert collision["id"] in {target["id"] for target in preview["linkable"]}
        assert hidden["name"] not in str(preview)
        create = {**preview["draft"], "preview_id": preview["preview_id"]}
        assert admin.post(APP_API, json=create).status_code == 409
        assert other.post(APP_API, json=create).status_code == 404
        update = {"preview_id": preview["preview_id"], "revision": original["revision"], "fields": ["tags"]}
        assert other.post(f"{APP_API}/{original['id']}/import", json=update).status_code == 404
        updated = admin.post(f"{APP_API}/{original['id']}/import", json=update)
        assert updated.status_code == 200, updated.text
        current = updated.json()
        assert current["id"] == original["id"] and current["description"] == listing["description"]
        assert current["version"] == "1.0" and current["source_repository"]["release_tag"] == "v5"
        assert current["source_repository"]["commit"] == COMMIT and current["tags"] == METADATA["topics"]
        assert admin.post(f"{APP_API}/{original['id']}/import", json=update).status_code == 409

        duplicate = add(admin, {**create, "separate_import": True})
        assert duplicate["id"] != original["id"] and duplicate["source_repository"] == current["source_repository"]
        assert admin.get(installed, params={"application_id": duplicate["id"]}).json()["packages"] == []
        renamed = admin.put(f"{APP_API}/{original['id']}", json={
            **listing, "name": "Renamed Desk Notes", "description": "An explicit new description",
            "links": {"repository": REPOSITORY_URL}, "revision": current["revision"],
        })
        assert renamed.json()["slug"] == original["slug"]
        options = admin.get(installed, params={"application_id": original["id"]}).json()
        assert [item["id"] for item in options["packages"]] == [str(package.id)]
        assert [item["id"] for item in options["instances"]] == [copy.json()["id"]]
        assert admin.post(f"{APPS}/{copy.json()['id']}/open").status_code == 200
        assert guest.get(f"/api/v1/apps/{original['slug']}").status_code == 404


def test_explicit_link_and_published_source_refresh_keep_listings_intact(admin, listing, monkeypatch):
    mock_github(monkeypatch, {
        API_PATH: METADATA, COMMIT_PATH: COMMIT.encode(), MANIFEST_PATH: VALID_MANIFEST.encode(),
        RELEASE_PATH: {"html_url": f"{REPOSITORY_URL}/releases/tag/v5", "tag_name": "v5"},
    })
    draft = add(admin, {"name": "Unlinked draft"})
    preview = admin.post(f"{IMPORTS}/github", json={"repository_url": REPOSITORY_URL}).json()
    path = f"{APP_API}/{draft['id']}/import"
    payload = {"preview_id": preview["preview_id"], "revision": draft["revision"]}
    assert admin.post(path, json=payload).status_code == 409
    linked = admin.post(path, json={**payload, "link_repository": True, "fields": ["repository"]})
    assert linked.status_code == 200, linked.text
    assert linked.json()["name"] == "Unlinked draft" and linked.json()["source_repository"]["repository_id"] == METADATA["id"]

    public = publish(admin, add(admin, {**listing, "links": {"repository": REPOSITORY_URL}, "installation_guide": ""}))
    path = f"{APP_API}/{public['id']}/import"
    payload = {"preview_id": preview["preview_id"], "revision": public["revision"]}
    assert admin.post(path, json={**payload, "fields": ["version"]}).status_code == 409
    saved = admin.post(path, json=payload).json()
    assert saved["status"] == "published" and saved["version"] == public["version"]
    assert saved["links"] == public["links"] and saved["description"] == public["description"]
    assert saved["source_repository"]["manifest_version"] == "1.2.0"


def test_source_only_publication_works_with_runtime_offline(settings, listing, monkeypatch):
    def offline(*_args, **_kwargs):
        raise AgentError(503, "Runtime offline.")

    monkeypatch.setattr(LocalAgent, "call", offline)
    app = create_app(settings.model_copy(update={"runtime_operator": "admin"}))
    with loopback_client(app) as admin, loopback_client(app) as guest:
        sign_in(admin)
        published = publish(admin, add(admin, {**listing, "links": {"repository": REPOSITORY_URL}, "installation_guide": ""}))
        path = f"/api/v1/apps/{published['slug']}"
        results = guest.get("/api/v1/apps?method=source").json()["items"]
        assert [item["slug"] for item in results] == [published["slug"]]
        public = guest.get(path).json()
        assert public["methods"] == ["source"] and public["links"]["repository"] == REPOSITORY_URL
        assert "package_release" not in public and "source_repository" not in public
        assert admin.get("/api/v1/apps").json()["total"] == 1
        assert admin.get("/api/v1/apps?installable=true").json()["total"] == 0
        assert admin.get(f"{APPS}/packages", params={"application_slug": published["slug"]}).json()["packages"] == []


def test_operator_catalog_checks_package_availability_once(settings, listing, monkeypatch):
    calls = []
    package = approved_package(catalog_slug="inventory")

    def agent(_self, command, _response, **_kwargs):
        calls.append(command.operation)
        return Packages(availability=Availability(available=True), packages=[package])

    monkeypatch.setattr(LocalAgent, "call", agent)
    app = create_app(settings.model_copy(update={"runtime_operator": "admin"}))
    with loopback_client(app) as admin, loopback_client(app) as guest:
        sign_in(admin)
        draft = next(item for item in admin.get(APP_API).json() if item["slug"] == "inventory")
        path = f"{APP_API}/{draft['id']}"
        existing = admin.get(path).json()
        edited = admin.put(path, json={**listing, "name": "Inventory", "revision": existing["revision"]}).json()
        publish(admin, edited)
        calls.clear()
        results = admin.get("/api/v1/apps?installable=true").json()["items"]
        assert len(results) == 1 and results[0]["slug"] == "inventory" and results[0]["installable"]
        assert guest.get("/api/v1/apps?installable=true").json()["items"] == []
        assert calls == ["packages"]

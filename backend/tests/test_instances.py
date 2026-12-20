import pytest

from app.main import create_app
from conftest import TEST_PASSWORD, add, make_client, sign_in, transition

APPS = "/api/v1/me/apps"
CONNECTION = {"display_name": "My test library", "launch_url": "http://192.168.50.20:8080/library"}


def test_external_lifecycle_and_persistence(admin, settings):
    created = admin.post(APPS, json=CONNECTION)
    assert created.status_code == 201
    instance = created.json()
    assert instance["application_slug"] is None
    assert instance["runtime_type"] == "external"
    assert instance["last_opened_at"] is None
    path = f"{APPS}/{instance['id']}"
    updated = admin.put(path, json={
        **CONNECTION, "display_name": "Family test library", "location_label": "Home lab",
        "icon": "box", "color": "mint", "installed_version": "1.0",
    })
    assert updated.status_code == 200
    assert updated.json()["location_label"] == "Home lab"
    assert admin.post(f"{path}/pin", json={"is_pinned": True}).json()["is_pinned"]
    assert not admin.post(f"{path}/pin", json={"is_pinned": False}).json()["is_pinned"]
    assert admin.post(f"{path}/pin", json={"is_pinned": True}).json()["is_pinned"]
    assert admin.post(f"{path}/open").json() == {"url": CONNECTION["launch_url"]}
    assert admin.get(path).json()["last_opened_at"]
    assert "launch_url" not in admin.get(APPS).json()[0]
    assert admin.patch("/api/v1/auth/me", json={"start_in_my_apps": True}).json()["start_in_my_apps"]

    with make_client(create_app(settings)) as restarted:
        assert sign_in(restarted).json()["start_in_my_apps"]
        assert restarted.get(path).json()["is_pinned"]
        assert restarted.get(path).json()["display_name"] == "Family test library"
        assert restarted.get(path).json()["last_opened_at"]
        assert restarted.delete(path).status_code == 204
        assert restarted.get(path).status_code == 404


def test_multiple_connections_and_catalog_independence(admin, listing):
    draft = add(admin, listing)
    assert admin.post(APPS, json={**CONNECTION, "application_slug": draft["slug"]}).status_code == 404
    published = transition(admin, draft, "publish")
    linked = {**CONNECTION, "application_slug": published["slug"], "icon": "catalog"}
    instances = [admin.post(APPS, json={**linked, "display_name": name}).json() for name in ("Office", "Family")]
    assert len({instance["id"] for instance in instances}) == 2
    assert all(instance["application_slug"] == published["slug"] for instance in instances)
    assert all(instance["catalog_icon"] == "wallet" for instance in instances)
    assert admin.delete(f"{APPS}/{instances[0]['id']}").status_code == 204
    public = admin.get(f"/api/v1/apps/{published['slug']}")
    assert public.status_code == 200
    assert CONNECTION["launch_url"] not in public.text
    assert len(admin.get(APPS).json()) == 1
    transition(admin, published, "archive")
    surviving = admin.get(f"{APPS}/{instances[1]['id']}").json()
    assert surviving["application_slug"] == published["slug"]
    assert surviving["catalog_icon"] is None


def test_guests_cannot_access_instances(client):
    for method, path in (
        ("GET", APPS), ("POST", APPS), ("GET", f"{APPS}/1"), ("PUT", f"{APPS}/1"),
        ("DELETE", f"{APPS}/1"), ("POST", f"{APPS}/1/open"), ("POST", f"{APPS}/1/pin"),
    ):
        assert client.request(method, path, json=CONNECTION).status_code == 401


def test_user_and_creator_instances_are_private_even_from_admin(admin, app):
    for role in ("user", "creator"):
        response = admin.post("/api/v1/admin/accounts", json={
            "username": f"invited-{role}", "display_name": f"Invited {role}",
            "password": TEST_PASSWORD, "role": role,
        })
        assert response.status_code == 201
    admin_only = admin.post(APPS, json=CONNECTION).json()
    with make_client(app) as user, make_client(app) as creator:
        sign_in(user, "invited-user")
        sign_in(creator, "invited-creator")
        assert user.get("/api/v1/manage/apps").status_code == 403
        assert user.get(APPS).json() == creator.get(APPS).json() == []
        assert user.get(f"{APPS}/{admin_only['id']}").status_code == 404
        user_only = user.post(APPS, json=CONNECTION).json()
        assert creator.post(APPS, json=CONNECTION).status_code == 201
        assert [item["id"] for item in admin.get(APPS).json()] == [admin_only["id"]]
        for outsider in (admin, creator):
            path = f"{APPS}/{user_only['id']}"
            for method, suffix, data in (
                ("GET", "", None), ("PUT", "", CONNECTION), ("DELETE", "", None),
                ("POST", "/open", None), ("POST", "/pin", {"is_pinned": False}),
            ):
                denied = outsider.request(method, path + suffix, json=data)
                assert denied.status_code == 404
                assert CONNECTION["launch_url"] not in denied.text
    assert admin.post(APPS, json={**CONNECTION, "owner_id": user_only["id"]}).status_code == 422


@pytest.mark.parametrize("url", [
    "javascript:alert(1)", "file:///tmp/file", "//localhost:8080", "https://user:pass@example.org",
    "http://localhost:8080/?access_token=credential", "https://host.example.org/#token=credential",
    "http://192.168.50.20:8080/space here",
])
def test_unsafe_launch_urls_are_rejected_without_echo(admin, url):
    response = admin.post(APPS, json={**CONNECTION, "launch_url": url})
    assert response.status_code == 422
    assert url not in response.text


@pytest.mark.parametrize("url", [
    "http://localhost:8080", "http://100.90.80.70:8080", "https://sample.example-tailnet.ts.net",
    "http://[::1]:8080", "https://app.example.org/path?view=grid#today",
])
def test_supported_local_and_external_addresses(admin, url):
    assert admin.post(APPS, json={**CONNECTION, "launch_url": url}).status_code == 201


def test_launch_requires_cookie_hostname_separation_and_same_origin_write(admin):
    instance = admin.post(APPS, json={**CONNECTION, "launch_url": "http://127.0.0.1:8080"}).json()
    path = f"{APPS}/{instance['id']}"
    assert admin.post(path + "/open", headers={"Origin": "https://other.example.org"}).status_code == 403
    assert admin.post(path + "/open").status_code == 422
    assert admin.get(path).json()["last_opened_at"] is None

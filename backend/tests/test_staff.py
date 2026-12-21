import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from conftest import TEST_PASSWORD, add, make_client, moderate, sign_in, transition

API = "/api/v1"


def test_account_password_minimum_follows_settings(admin, settings):
    data = {"username": "test-user", "display_name": "Test User", "role": "user", "password": "x"}
    assert admin.get(f"{API}/admin/account-policy").json() == {"minimum_length": 12}
    assert admin.post(f"{API}/admin/accounts", json=data).status_code == 422
    with make_client(create_app(settings.model_copy(update={"password_min_length": 1}))) as local:
        sign_in(local)
        assert local.get(f"{API}/admin/account-policy").json() == {"minimum_length": 1}
        assert local.post(f"{API}/admin/accounts", json={**data, "password": ""}).status_code == 422
        assert local.post(f"{API}/admin/accounts", json=data).status_code == 201


def test_lan_origin_allows_catalog_and_sign_in(settings):
    lan = Settings(
        _env_file=None, profile="local", data_dir=settings.data_dir, database_url=None,
        frontend_port=settings.frontend_port, backend_port=settings.backend_port, lan_ip="192.168.50.8",
    )
    url = f"http://{lan.lan_ip}:{lan.frontend_port}"
    with TestClient(create_app(lan), base_url=url, headers={"X-VibeHub-Request": "1", "Origin": url}) as client:
        assert client.get(f"{API}/catalog").status_code == 200
        sign_in(client)
        assert client.get(f"{API}/auth/me").json()["role"] == "admin"


def test_session_cookie_and_logout(client, settings):
    response = sign_in(client)
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=strict" in cookie and "Path=/api/v1" in cookie
    assert "password_hash" not in response.json()
    session_token = client.cookies.get(settings.cookie_name)
    assert client.get(f"{API}/auth/me").json()["role"] == "admin"
    assert client.post(f"{API}/auth/logout").status_code == 204
    client.cookies.set(settings.cookie_name, session_token)
    assert client.get(f"{API}/auth/me").json() is None


def test_unsafe_methods_require_same_origin_marker(admin):
    response = admin.post(f"{API}/auth/logout", headers={"Origin": "https://other.example.org"})
    assert response.status_code == 403
    del admin.headers["X-VibeHub-Request"]
    assert admin.post(f"{API}/auth/logout").status_code == 403
    assert admin.get(f"{API}/auth/me").json()["role"] == "admin"


def test_studio_scope_review_and_revoking_access(admin, app, listing):
    viber_ids = {}
    for username in ("viber-one", "viber-two"):
        result = admin.post(f"{API}/admin/accounts", json={
            "username": username, "display_name": username, "password": TEST_PASSWORD,
        })
        assert result.status_code == 201
        viber_ids[username] = result.json()["id"]

    with make_client(app) as first, make_client(app) as second:
        sign_in(first, "viber-one")
        sign_in(second, "viber-two")
        own = add(first, listing)
        path = f"{API}/manage/apps/{own['id']}"
        assert [item["id"] for item in first.get(f"{API}/manage/apps").json()] == [own["id"]]
        assert second.get(f"{API}/manage/apps").json() == []
        assert second.get(path).status_code == 404
        assert second.put(path, json={**listing, "revision": own["revision"]}).status_code == 404
        assert second.post(f"{path}/transition", json={"action": "archive", "revision": own["revision"]}).status_code == 404
        moderation = f"{API}/admin/apps/{own['id']}"
        assert first.post(f"{moderation}/transition", json={"action": "publish", "revision": own["revision"]}).status_code == 403
        assert first.patch(f"{moderation}/featured", json={"is_featured": True, "revision": own["revision"]}).status_code == 403
        assert first.get(f"{API}/admin/accounts").status_code == 403
        assert admin.get(path).status_code == 404
        assert admin.get(moderation).status_code == 404
        submitted = transition(first, own, "submit")
        assert admin.get(moderation).json()["status"] == "pending_review"
        withdrawn = transition(first, submitted, "withdraw")
        assert withdrawn["visibility"] == "private"
        assert admin.get(moderation).status_code == 404
        submitted = transition(first, withdrawn, "submit")
        published = moderate(admin, submitted, "publish")
        edited = first.put(path, json={**listing, "version": "2", "revision": published["revision"]}).json()
        assert edited["status"] == "draft"
        assert first.get(f"{API}/apps/{own['slug']}").status_code == 404
        assert admin.get(moderation).status_code == 404
        assert admin.patch(f"{API}/admin/accounts/{viber_ids['viber-one']}", json={"is_active": False}).status_code == 200
        assert first.get(f"{API}/auth/me").json() is None
        assert first.get(path).status_code == 401


def test_category_management_keeps_stable_addresses(admin, listing):
    created = admin.post(f"{API}/admin/categories", json={"name": "Pets", "icon": "heart", "position": 3}).json()
    detail = f"{API}/admin/categories/{created['id']}"
    edited = admin.put(detail, json={"name": "Pets & Animals", "icon": "heart", "position": 3}).json()
    assert edited["slug"] == created["slug"]
    item = add(admin, {**listing, "category_id": edited["id"]})
    assert admin.delete(detail).status_code == 409
    assert admin.put(
        f"{API}/manage/apps/{item['id']}", json={**listing, "revision": item["revision"]},
    ).status_code == 200
    assert admin.delete(detail).status_code == 204


@pytest.mark.parametrize("url", [
    "javascript:alert(1)", "file:///secret", "//example.org", "https://user:password@example.org",
    "http://127.0.0.1:8080", "http://192.168.0.1", "https://project.local", "https://ex ample.org",
])
def test_invalid_or_private_urls_are_rejected(admin, listing, url):
    response = admin.post(f"{API}/manage/apps", json={**listing, "links": {"live": url}})
    assert response.status_code == 422
    assert url not in response.text


def test_github_links_and_publish_requirements(admin, listing):
    invalid = {**listing, "links": {**listing["links"], "download": "https://example.org/release.zip"}}
    assert admin.post(f"{API}/manage/apps", json=invalid).status_code == 422
    wrong_repo = {**listing, "links": {**listing["links"], "download": "https://github.com/other/app/releases"}}
    assert admin.post(f"{API}/manage/apps", json=wrong_repo).status_code == 422
    draft = add(admin, {**listing, "links": {}, "version": "", "privacy_information": ""})
    response = admin.post(f"{API}/manage/apps/{draft['id']}/transition", json={
        "action": "submit", "revision": draft["revision"],
    })
    assert response.status_code == 422
    assert "privacy information" in response.json()["detail"]
    assert "version" in response.json()["detail"]
    assert "distribution option" in response.json()["detail"]

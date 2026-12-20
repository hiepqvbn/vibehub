from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from app.main import create_app
from conftest import TEST_PASSWORD, add, make_client, publish, sign_in, transition

API = "/api/v1"
REGISTRATION = {
    "username": "registered-viber",
    "display_name": "Registered Viber",
    "password": TEST_PASSWORD,
    "confirm_password": TEST_PASSWORD,
}


def test_local_registration_validates_credentials_and_issues_only_viber_sessions(settings):
    settings = settings.model_copy(update={"runtime_operator": "reserved-operator"})
    with make_client(create_app(settings)) as client:
        assert client.get(f"{API}/auth/registration").json() == {"enabled": True, "minimum_length": 12}
        for path in ("me/saved", "manage/apps", "admin/overview", "me/apps/packages"):
            assert client.get(f"{API}/{path}").status_code == 401

        url = f"{API}/auth/register"
        for change in ({"role": "admin"}, {"username": "a b"}, {"confirm_password": "different"},
                       {"password": "short", "confirm_password": "short"}):
            result = client.post(url, json={**REGISTRATION, **change})
            assert result.status_code == 422
            assert TEST_PASSWORD not in result.text
        assert client.post(url, json=REGISTRATION, headers={"Origin": "https://other.example.org"}).status_code == 403
        assert client.post(url, json={**REGISTRATION, "username": "Reserved-Operator"}).status_code == 409
        result = client.post(url, json={**REGISTRATION, "username": "Registered-Viber"})
        assert result.status_code == 201, result.text
        user = result.json()
        assert user["role"] == "user" and user["username"] == "registered-viber"
        assert "password_hash" not in user
        assert "HttpOnly" in result.headers["set-cookie"]
        assert client.get(f"{API}/auth/me").json()["id"] == user["id"]
        assert client.get(f"{API}/manage/apps").json() == []
        assert client.get(f"{API}/admin/overview").status_code == 403
        assert client.get(f"{API}/me/apps/packages").json()["enabled"] is False
        assert client.post(f"{API}/auth/logout").status_code == 204
        assert client.post(url, json=REGISTRATION).status_code == 409
        sign_in(client, user["username"])


def test_registration_can_be_disabled_and_has_its_own_attempt_limit(settings):
    url = f"{API}/auth/register"
    with make_client(create_app(settings.model_copy(update={"self_registration": False}))) as disabled:
        assert disabled.get(f"{API}/auth/registration").json()["enabled"] is False
        assert disabled.post(url, json=REGISTRATION).status_code == 403

    with make_client(create_app(settings)) as client:
        short = {**REGISTRATION, "password": "x", "confirm_password": "x"}
        for _ in range(5):
            assert client.post(url, json=short).status_code == 422
        assert client.post(url, json=REGISTRATION).status_code == 429
        sign_in(client)


def test_saved_persists_across_restart_and_stays_independent(admin, app, settings, listing):
    public = publish(admin, add(admin, listing))
    private = add(admin, {"name": "Private draft"})
    slug = public["slug"]
    saved = f"{API}/me/saved"
    with make_client(app) as first, make_client(app) as second:
        signed_up = first.post(f"{API}/auth/register", json=REGISTRATION)
        assert signed_up.status_code == 201
        owner_id = signed_up.json()["id"]
        signed_up = second.post(f"{API}/auth/register", json={**REGISTRATION, "username": "another-viber"})
        assert signed_up.status_code == 201
        assert first.put(f"{saved}/{private['slug']}").status_code == 404
        assert second.post(f"{saved}/import", json={"account_id": owner_id, "slugs": [slug]}).status_code == 409
        imported = first.post(f"{saved}/import", json={
            "account_id": owner_id, "slugs": [slug, slug, private["slug"], "missing"],
        })
        assert imported.json() == {"imported": 1, "available": 1}
        assert first.put(f"{saved}/{slug}").status_code == 204
        assert [item["slug"] for item in first.get(saved).json()] == [slug]
        assert second.get(saved).json() == admin.get(saved).json() == []
        assert first.get(f"{API}/me/apps").json() == []

    with make_client(create_app(settings)) as restarted:
        sign_in(restarted, REGISTRATION["username"])
        assert [item["slug"] for item in restarted.get(saved).json()] == [slug]
        launch = restarted.post(f"{API}/me/apps", json={
            "display_name": "My shortcut", "launch_url": "https://planner.example.org",
            "application_slug": slug,
        })
        assert launch.status_code == 201
        assert restarted.delete(f"{saved}/{slug}").status_code == 204
        assert restarted.get(saved).json() == []
        assert len(restarted.get(f"{API}/me/apps").json()) == 1
        assert restarted.put(f"{saved}/{slug}").status_code == 204
        transition(admin, public, "archive")
        assert restarted.get(saved).json() == []
        assert len(restarted.get(f"{API}/me/apps").json()) == 1


def test_admin_overview_and_last_active_admin_protection(admin, app):
    first_id = admin.get(f"{API}/auth/me").json()["id"]
    base = f"{API}/admin/accounts"
    overview = admin.get(f"{API}/admin/overview").json()
    assert overview == {
        "accounts": 1, "published_apps": 0, "pending_submissions": 0, "approved_packages": None,
        "managed_instances": 0, "runtime": None,
        "runtime_reason": "Managed installation is available to the configured operator on this Mac.",
    }
    assert admin.get(f"{API}/admin/settings").json()["registration_enabled"]
    assert admin.patch(f"{base}/{first_id}", json={"is_active": False}).status_code == 409
    assert admin.patch(f"{base}/{first_id}/role", json={"role": "user"}).status_code == 409

    added = admin.post(base, json={"username": "second-admin", "display_name": "Second Admin", "password": TEST_PASSWORD})
    assert added.status_code == 201
    second_id = added.json()["id"]
    assert admin.patch(f"{base}/{second_id}/role", json={"role": "admin"}).json()["role"] == "admin"

    ready = Barrier(2)
    with make_client(app) as second, ThreadPoolExecutor(2) as executor:
        sign_in(second, "second-admin")

        def demote_self(client, account_id):
            ready.wait(timeout=5)
            return client.patch(f"{base}/{account_id}/role", json={"role": "user"}).status_code

        pending = [executor.submit(demote_self, client, account_id)
                   for client, account_id in ((admin, first_id), (second, second_id))]
        assert sorted(result.result(timeout=10) for result in pending) == [200, 409]
        for client in (admin, second):
            account = client.get(f"{API}/auth/me").json()
            if account["role"] == "admin":
                assert client.get(f"{API}/admin/overview").json()["accounts"] == 2
            else:
                assert client.get(f"{API}/admin/overview").status_code == 403
                assert client.get(f"{API}/manage/apps").status_code == 200


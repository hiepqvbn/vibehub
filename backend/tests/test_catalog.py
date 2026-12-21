from conftest import add, make_client, moderate, publish, transition

from app.core.config import Settings
from app.db.database import engine_for, migrate, session_factory
from app.main import create_app
from app.seed import seed_demo

API = "/api/v1"


def test_initial_categories_and_private_starter_drafts(client):
    meta = client.get(f"{API}/catalog").json()
    assert [item["name"] for item in meta["categories"]] == [
        "Home & Family", "Money", "Productivity", "Health & Fitness", "Learning", "Hobbies", "Utilities",
    ]
    assert meta["demo"] is False
    assert client.get(f"{API}/apps").json()["total"] == 0
    assert client.get(f"{API}/apps/inventory").status_code == 404
    assert client.get(f"{API}/manage/apps").status_code == 401


def test_publish_filters_detail_and_restart(admin, listing, settings):
    draft = add(admin, listing)
    assert draft["methods"] == ["browser", "download", "source", "self_host"]
    updated = admin.put(
        f"{API}/manage/apps/{draft['id']}",
        json={**listing, "version": "1.2", "revision": draft["revision"]},
    ).json()
    published = publish(admin, updated)
    feature_result = admin.patch(
        f"{API}/admin/apps/{draft['id']}/featured",
        json={"revision": published["revision"], "is_featured": True},
    )
    assert feature_result.status_code == 200
    second = add(admin, {**listing, "name": "Another Ledger", "links": {"live": "https://second.example.org"}})
    publish(admin, second)
    apps = admin.get(f"{API}/apps", params={
        "q": "quan ly chi tieu", "category": "money", "tag": "chi tieu",
        "method": "download", "platform": "ios", "sort": "name",
    }).json()
    assert [item["slug"] for item in apps["items"]] == [draft["slug"]]
    assert admin.get(f"{API}/apps", params={"q": "manage my expenses"}).json()["total"] == 2
    assert admin.get(f"{API}/apps", params={"q": "so tien gia dinh"}).json()["total"] == 1
    assert admin.get(f"{API}/apps", params={"q": "record baby feeding"}).json()["total"] == 0
    assert admin.get(f"{API}/apps", params={"featured": True}).json()["total"] == 1
    assert admin.get(f"{API}/apps", params={"sort": "name", "size": 1}).json()["items"][0]["name"] == "Another Ledger"
    assert admin.get(f"{API}/apps", params={"page": 2, "size": 1}).json()["items"][0]["slug"] == draft["slug"]
    assert admin.get(f"{API}/apps", params=[("slugs", second["slug"]), ("slugs", "missing")]).json()["total"] == 1
    assert admin.get(f"{API}/apps", params={"category": "hobbies", "tag": "chi tieu"}).json()["total"] == 0

    with make_client(create_app(settings)) as restarted:
        public = restarted.get(f"{API}/apps/{draft['slug']}").json()
        assert public["version"] == "1.2"
        assert public["is_featured"] is True
        assert public["related"][0]["slug"] == second["slug"]
        assert not {"visibility", "status", "review_note", "id", "keywords", "password_hash"}.intersection(public)


def test_status_transitions_and_stale_updates(admin, listing):
    draft = add(admin, listing)
    pending = transition(admin, draft, "submit")
    assert admin.get(f"{API}/apps/{draft['slug']}").status_code == 404
    stale = admin.put(f"{API}/manage/apps/{draft['id']}", json={**listing, "revision": draft["revision"]})
    assert stale.status_code == 409
    rejected = moderate(admin, pending, "reject", "Clarify which devices are supported.")
    assert rejected["review_note"].startswith("Clarify")
    assert admin.get(f"{API}/apps/{draft['slug']}").status_code == 404
    published = publish(admin, rejected)
    saved = admin.put(
        f"{API}/admin/apps/{draft['id']}", json={**listing, "version": "1.1", "revision": published["revision"]},
    ).json()
    assert saved["status"] == "published"
    featured = admin.patch(f"{API}/admin/apps/{draft['id']}/featured", json={
        "revision": saved["revision"], "is_featured": True,
    }).json()
    archived = moderate(admin, featured, "archive")
    assert archived["is_featured"] is False
    assert admin.get(f"{API}/apps/{draft['slug']}").status_code == 404
    restored = transition(admin, archived, "restore")
    assert restored["status"] == "draft" and restored["visibility"] == "private"
    assert admin.get(f"{API}/admin/apps/{draft['id']}").status_code == 404
    assert admin.get(f"{API}/apps/{draft['slug']}").status_code == 404


def test_demo_catalog_is_separate(settings):
    demo = Settings(
        _env_file=None, data_dir=settings.data_dir, profile="demo", database_url=None,
    )
    migrate(demo)
    engine = engine_for(demo)
    try:
        with session_factory(engine)() as db:
            assert seed_demo(db) == 6
            assert seed_demo(db) == 0
    finally:
        engine.dispose()
    with make_client(create_app(settings)) as local_client, make_client(create_app(demo)) as demo_client:
        assert local_client.get(f"{API}/apps").json()["total"] == 0
        assert demo_client.get(f"{API}/apps").json()["total"] == 6
        assert demo_client.get(f"{API}/catalog").json()["demo"] is True
        assert demo_client.get(f"{API}/auth/registration").json()["enabled"] is False

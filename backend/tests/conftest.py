import pytest
from fastapi.testclient import TestClient

from app import repositories as repo
from app.core.config import Settings
from app.db.database import engine_for, migrate, session_factory
from app.main import create_app
from app.schemas import AccountInput
from app.seed import seed_drafts
from app.services.accounts import stage_account

TEST_PASSWORD = "a-local-test-password"
BASE_URL = "http://127.0.0.1:5175"
WRITE_HEADERS = {"X-VibeHub-Request": "1", "Origin": BASE_URL}


@pytest.fixture
def settings(tmp_path):
    config = Settings(
        _env_file=None, profile="local", frontend_port=5175, backend_port=8800,
        data_dir=tmp_path, database_url=None,
    )
    migrate(config)
    engine = engine_for(config)
    try:
        with session_factory(engine)() as db:
            owner = stage_account(db, AccountInput(
                username="admin", display_name="Test Administrator", password=TEST_PASSWORD,
            ), "admin")
            seed_drafts(db, owner)
            repo.commit(db)
    finally:
        engine.dispose()
    return config


def make_client(app):
    return TestClient(app, base_url=BASE_URL, headers=WRITE_HEADERS)


@pytest.fixture
def app(settings):
    return create_app(settings)


@pytest.fixture
def client(app):
    with make_client(app) as instance:
        yield instance


def sign_in(client, username="admin"):
    response = client.post("/api/v1/auth/login", json={"username": username, "password": TEST_PASSWORD})
    assert response.status_code == 200, response.text
    return response


@pytest.fixture
def admin(client):
    sign_in(client)
    return client


@pytest.fixture
def listing(client):
    money = next(item for item in client.get("/api/v1/catalog").json()["categories"] if item["slug"] == "money")
    return {
        "name": "Sổ Tiền Gia Đình",
        "short_description": "Track household spending and review everyday expenses.",
        "category_id": money["id"],
        "description": "A ledger for managing family expenses.",
        "problem_statement": "See how much you spend each month.",
        "privacy_information": "Entries stay on the user's device.",
        "license": "MIT",
        "version": "1.0",
        "platforms": ["web", "ios"],
        "tags": ["Chi tiêu", "Budgeting"],
        "keywords": ["quản lý chi tiêu", "manage my expenses"],
        "features": ["Record monthly spending"],
        "links": {
            "live": "https://budget.example.org",
            "repository": "https://github.com/example-org/ledger",
            "download": "https://github.com/example-org/ledger/releases/latest",
        },
        "installation_guide": "Follow the release instructions in the repository.",
    }


def add(client, listing):
    response = client.post("/api/v1/manage/apps", json=listing)
    assert response.status_code == 201, response.text
    return response.json()


def transition(client, app, action):
    response = client.post(
        f"/api/v1/manage/apps/{app['id']}/transition",
        json={"action": action, "revision": app["revision"]},
    )
    assert response.status_code == 200, response.text
    return response.json()


def moderate(client, app, action, note=""):
    response = client.post(
        f"/api/v1/admin/apps/{app['id']}/transition",
        json={"action": action, "revision": app["revision"], "note": note},
    )
    assert response.status_code == 200, response.text
    return response.json()


def publish(client, app):
    return moderate(client, transition(client, app, "submit"), "publish")

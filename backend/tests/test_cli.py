import sys

import pytest
from conftest import TEST_PASSWORD, make_client, sign_in

from app import cli
from app.core.config import Settings
from app.main import create_app


def test_create_admin_prompts_and_creates_editable_drafts(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("VIBEHUB_PROFILE", "local")
    monkeypatch.setenv("VIBEHUB_DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'bootstrap.sqlite3'}")
    monkeypatch.setenv("VIBEHUB_FRONTEND_PORT", "5175")
    monkeypatch.setenv("VIBEHUB_BACKEND_PORT", "8800")
    monkeypatch.setattr(sys, "argv", ["app.cli", "create-admin", "--username", "new-admin", "--display-name", "New Admin"])
    prompts = []

    def enter_password(prompt):
        prompts.append(prompt)
        return TEST_PASSWORD

    monkeypatch.setattr(cli.getpass, "getpass", enter_password)
    cli.main()
    assert len(prompts) == 2
    assert TEST_PASSWORD not in capsys.readouterr().out

    with make_client(create_app(Settings())) as client:
        sign_in(client, "new-admin")
        drafts = client.get("/api/v1/manage/apps").json()
        assert {draft["name"] for draft in drafts} == {"Inventory", "Babylog", "Asset Management"}
        assert {draft["status"] for draft in drafts} == {"draft"}
        assert all(not draft["methods"] for draft in drafts)
        assert client.get("/api/v1/apps").json()["total"] == 0


def test_create_user_and_reset_with_one_character(tmp_path, monkeypatch):
    monkeypatch.setenv("VIBEHUB_PROFILE", "local")
    monkeypatch.setenv("VIBEHUB_DATABASE_URL", f"sqlite+pysqlite:///{tmp_path / 'short-password.sqlite3'}")
    monkeypatch.setenv("VIBEHUB_PASSWORD_MIN_LENGTH", "1")
    monkeypatch.setattr(cli.getpass, "getpass", lambda _prompt: "x")
    for role in ("admin", "user"):
        monkeypatch.setattr(sys, "argv", [
            "app.cli", f"create-{role}", "--username", f"test-{role}", "--display-name", f"Test {role}",
        ])
        cli.main()
    with make_client(create_app(Settings())) as client:
        for role in ("admin", "user"):
            login = client.post("/api/v1/auth/login", json={"username": f"test-{role}", "password": "x"})
            assert login.status_code == 200
            assert login.json()["role"] == role
        assert client.get("/api/v1/manage/apps").status_code == 403

        monkeypatch.setattr(sys, "argv", ["app.cli", "reset-password", "--username", "test-user"])
        monkeypatch.setattr(cli.getpass, "getpass", lambda _prompt: "y")
        cli.main()

        assert client.get("/api/v1/auth/me").json() is None
        assert client.post("/api/v1/auth/login", json={"username": "test-user", "password": "x"}).status_code == 401
        assert client.post("/api/v1/auth/login", json={"username": "test-user", "password": "y"}).status_code == 200


def test_empty_password_is_rejected_even_in_test_mode(monkeypatch):
    monkeypatch.setattr(cli.getpass, "getpass", lambda _prompt: "")
    with pytest.raises(cli.Problem) as error:
        cli.read_password(1)
    assert error.value.status == 422

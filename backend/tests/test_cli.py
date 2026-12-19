import sys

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

import sqlite3
from contextlib import closing
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.core.config import BACKEND, Settings
from app.db.database import engine_for, migrate
from app.main import create_app
from app.services.accounts import passwords, token_digest
from conftest import TEST_PASSWORD, make_client


def test_migration_preserves_existing_accounts_sessions_and_public_catalog(tmp_path):
    settings = Settings(_env_file=None, data_dir=tmp_path, database_url=None, profile="local", lan_ip=None)
    engine = engine_for(settings)
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.attributes["engine"] = engine
    command.upgrade(cfg, "0001_catalog")
    token = "x" * 43
    with engine.begin() as db:
        db.execute(text("""
            INSERT INTO users (id, username, display_name, role, password_hash, is_active, created_at, updated_at)
            VALUES (1, 'before-upgrade', 'Before Upgrade', 'admin', :hash, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """), {"hash": passwords.hash(TEST_PASSWORD)})
        db.execute(text("""
            INSERT INTO login_sessions (token_digest, user_id, expires_at) VALUES (:digest, 1, '2099-01-01 00:00:00')
        """), {"digest": token_digest(token)})
        db.execute(text("""
            INSERT INTO applications (
               slug, name, short_description, description, problem_statement, creator_id, category_id,
               version, license, privacy_information, installation_guide, tags, features, screenshots,
               links, platforms, keywords, status, review_note, published_at, created_at, updated_at, revision
            ) VALUES (
               'legacy-test', 'Legacy Test', 'Catalog entry before upgrade', '', '', 1, 1,
               '1.0', 'MIT', '', '', '[]', '[]', '[]', '{}', '[]', '[]', 'published', '',
               CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 3
            )
        """))
    command.upgrade(cfg, "0002_my_apps")
    with engine.begin() as db:
        db.execute(text("""
            INSERT INTO app_instances (
                id, owner_id, application_id, display_name, icon, color, launch_url, installed_version,
                is_pinned, last_opened_at, created_at, updated_at
            ) VALUES (
                12, 1, 1, 'Saved connection', 'box', 'mint', 'http://localhost:9187', '1.0',
                1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            )
        """))
    engine.dispose()

    migrate(settings)
    backups = sorted((tmp_path / "backups").glob("vibehub-before-*.sqlite3"))
    assert len(backups) == 2
    assert backups[-1].stat().st_mode & 0o077 == 0
    with closing(sqlite3.connect(backups[-1])) as original:
        assert original.execute("SELECT version_num FROM alembic_version").fetchone() == ("0002_my_apps",)
        assert original.execute("SELECT display_name FROM app_instances").fetchone() == ("Saved connection",)
    with make_client(create_app(settings)) as client:
        client.cookies.set(settings.cookie_name, token)
        assert client.get("/api/v1/auth/me").json()["username"] == "before-upgrade"
        assert client.get("/api/v1/apps/legacy-test").json()["name"] == "Legacy Test"
        assert client.get("/api/v1/manage/apps").json()[0]["status"] == "published"
        old = client.get("/api/v1/me/apps/12").json()
        assert old["launch_url"] == "http://localhost:9187"
        assert old["runtime_type"] == "external"
        assert old["is_pinned"] and old["last_opened_at"]


def test_v04a_upgrade_preserves_creator_ownership_and_runtime_references(tmp_path):
    settings = Settings(_env_file=None, data_dir=tmp_path, database_url=None, profile="local", lan_ip=None)
    engine = engine_for(settings)
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.attributes["engine"] = engine
    command.upgrade(cfg, "0003_managed_runtime")
    assert settings.sqlite_path is not None
    token = "t" * 43
    role_hash = passwords.hash(TEST_PASSWORD)
    references = {name: uuid4().hex for name in ("runtime_id", "package_id", "install_key")}
    with engine.begin() as db:
        db.execute(text("""
            INSERT INTO users (id, username, display_name, role, password_hash, is_active, start_in_my_apps,
                               created_at, updated_at)
            VALUES (8, 'legacy-creator', 'Legacy Creator', 'creator', :hash, 1, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """), {"hash": role_hash})
        db.execute(text("""
            INSERT INTO login_sessions (token_digest, user_id, expires_at) VALUES (:digest, 8, '2099-01-01 00:00:00')
        """), {"digest": token_digest(token)})
        for index, status in enumerate(("draft", "pending_review", "published", "rejected", "archived"), start=1):
            db.execute(text("""
                INSERT INTO applications (
                    id, slug, name, short_description, description, problem_statement, creator_id, category_id,
                    version, license, privacy_information, installation_guide, tags, features, screenshots, links,
                    platforms, keywords, status, review_note, published_at, created_at, updated_at, revision
                ) VALUES (
                    :id, :slug, :status, 'Original summary', '', '', 8, 1, '1.0', '', '', '', '[]', '[]', '[]',
                    '{}', '[]', '[]', :status, '', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 5
                )
            """), {"id": index, "slug": f"legacy-{index}", "status": status})
        db.execute(text("""
            INSERT INTO app_instances (id, owner_id, application_id, display_name, icon, color, runtime_type,
                                       runtime_id, package_id, install_key, created_at, updated_at)
            VALUES (9, 8, 1, 'Legacy managed copy', 'box', 'indigo', 'managed_container', :runtime_id,
                    :package_id, :install_key, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """), references)
    engine.dispose()

    migrate(settings)
    [backup] = list((tmp_path / "backups").glob("vibehub-before-*.sqlite3"))
    with closing(sqlite3.connect(backup)) as before, closing(sqlite3.connect(settings.sqlite_path)) as after:
        assert before.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert after.execute("PRAGMA foreign_key_check").fetchall() == []
        assert after.execute("SELECT id, role, password_hash, start_in_my_apps FROM users").fetchone() == (8, "user", role_hash, 1)
        for table, extra in (("applications", "visibility"), ("app_instances", "initial_install_name"), ("login_sessions", None)):
            columns = ", ".join(row[1] for row in after.execute(f"PRAGMA table_info({table})") if row[1] != extra)
            assert before.execute(f"SELECT {columns} FROM {table} ORDER BY 1").fetchall() == after.execute(
                f"SELECT {columns} FROM {table} ORDER BY 1",
            ).fetchall()
        assert after.execute("SELECT visibility FROM applications ORDER BY id").fetchall() == [
            (value,) for value in ("private", "catalog", "catalog", "catalog", "private")
        ]

    with make_client(create_app(settings)) as client:
        client.cookies.set(settings.cookie_name, token)
        user = client.get("/api/v1/auth/me").json()
        assert user["id"] == 8 and user["role"] == "user" and user["start_in_my_apps"]
        assert len(client.get("/api/v1/manage/apps").json()) == 5
        assert client.get("/api/v1/apps/legacy-3").status_code == 200
        assert client.get("/api/v1/apps/legacy-1").status_code == 404
        assert client.get("/api/v1/me/apps/9").json()["application_slug"] == "legacy-1"

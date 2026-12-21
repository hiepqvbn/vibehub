import os
import socket
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from urllib.error import URLError
from urllib.request import urlopen

from dev import HOST, ROOT

from app import repositories as repo
from app.core.config import Settings
from app.db.database import engine_for, migrate, session_factory
from app.schemas import AccountInput
from app.seed import seed_drafts
from app.services.accounts import stage_account


def available_ports() -> tuple[int, int]:
    with socket.socket() as web, socket.socket() as api:
        web.bind((HOST, 0))
        api.bind((HOST, 0))
        return web.getsockname()[1], api.getsockname()[1]


def wait_until_ready(server: subprocess.Popen, url: str) -> None:
    deadline = time.monotonic() + 25
    while server.poll() is None and time.monotonic() < deadline:
        try:
            with urlopen(f"{url}/api/v1/catalog", timeout=1) as response:
                if response.status == 200:
                    return
        except URLError:
            time.sleep(0.2)
    raise SystemExit("The isolated browser test server did not start.")


def run(directory: str) -> int:
    frontend, backend = available_ports()
    db_url = f"sqlite+pysqlite:///{Path(directory) / 'browser.sqlite3'}"
    image = os.environ.get("VIBEHUB_TEST_IMAGE")
    settings = Settings(
        _env_file=None, profile="local", data_dir=Path(directory), database_url=db_url,
        frontend_port=frontend, backend_port=backend, lan_ip=None, self_registration=True,
        runtime_operator="browser-admin" if image else "", runtime_gui_approval=bool(image),
    )
    migrate(settings)
    engine = engine_for(settings)
    password = token_urlsafe(24)
    try:
        with session_factory(engine)() as db:
            owner = stage_account(db, AccountInput(
                username="browser-admin", display_name="Browser Test Admin", password=password,
            ), "admin")
            seed_drafts(db, owner)
            repo.commit(db)
    finally:
        engine.dispose()
    url = f"http://{HOST}:{frontend}"
    env = {
        **os.environ,
        "VIBEHUB_PROFILE": "local",
        "VIBEHUB_LAN_IP": "",
        "VIBEHUB_PASSWORD_MIN_LENGTH": "1",
        "VIBEHUB_SELF_REGISTRATION": "true",
        "VIBEHUB_DATA_DIR": directory,
        "VIBEHUB_DATABASE_URL": db_url,
        "VIBEHUB_FRONTEND_PORT": str(frontend),
        "VIBEHUB_BACKEND_PORT": str(backend),
        "VIBEHUB_RUNTIME_OPERATOR": settings.runtime_operator,
        "VIBEHUB_RUNTIME_GUI_APPROVAL": str(settings.runtime_gui_approval).lower(),
        "VIBEHUB_VITE_CACHE_DIR": str(Path(directory) / "vite-cache"),
    }
    with ExitStack() as stack:
        if image:
            sys.path.insert(0, str(ROOT / "backend" / "tests"))
            from runtime_test_support import InventoryRuntime
            from runtime_agent.preparation import prepare

            runtime = InventoryRuntime(settings, image, range(19840, 19880))
            stack.callback(runtime.clean)
            prepare(runtime.store, settings.runtime_docker_socket, ROOT / "backend/tests/fixtures/inventory-v03.yaml",
                    "inventory-v03", image, image)
            stack.enter_context(runtime.running())
        with subprocess.Popen([sys.executable, "scripts/dev.py"], cwd=ROOT, env=env) as server:
            try:
                wait_until_ready(server, url)
                return subprocess.call(
                    ["npm", "run", "test:browser"], cwd=ROOT / "frontend",
                    env={**env, "VIBEHUB_TEST_URL": url, "VIBEHUB_TEST_PASSWORD": password},
                )
            finally:
                if server.poll() is None:
                    server.terminate()
                    server.wait(timeout=15)


if __name__ == "__main__":
    with TemporaryDirectory(prefix="vibehub-browser-", dir="/tmp") as directory:
        raise SystemExit(run(directory))

import errno
import os
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import Settings
from app.db.database import migrate

HOST = "127.0.0.1"


def check_port(host: str, port: int, label: str) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
        except OSError as error:
            message = f"Cannot listen on {host}:{port} ({error.strerror})."
            if error.errno == errno.EADDRINUSE:
                message += f" Set VIBEHUB_{label}_PORT to an available port."
            raise SystemExit(message) from None


def terminate(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()


def main() -> int:
    settings = Settings()
    frontend_host = str(settings.lan_ip) if settings.lan_ip is not None else HOST
    check_port(frontend_host, settings.frontend_port, "FRONTEND")
    check_port(HOST, settings.backend_port, "BACKEND")
    frontend_env = {
        **os.environ,
        "VIBEHUB_PROFILE": settings.profile,
        "VIBEHUB_FRONTEND_PORT": str(settings.frontend_port),
        "VIBEHUB_BACKEND_PORT": str(settings.backend_port),
    }
    frontend = ["npm", "run", "dev"]
    if settings.lan_ip is not None:
        result = subprocess.run(["npm", "run", "build"], cwd=ROOT / "frontend", env=frontend_env)
        if result.returncode:
            return result.returncode
        frontend = ["npm", "run", "preview", "--", "--host", frontend_host]
    migrate(settings)
    children: list[subprocess.Popen] = []

    def interrupt(_signum, _frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupt)
    print(f"VibeHub ({settings.profile}) → http://{frontend_host}:{settings.frontend_port}", flush=True)
    try:
        children.append(subprocess.Popen(
            [
                sys.executable, "-m", "uvicorn", "app.main:create_app", "--factory", "--reload",
                "--reload-dir", "app", "--host", HOST, "--port", str(settings.backend_port),
                "--no-proxy-headers",
            ],
            cwd=ROOT / "backend", start_new_session=True,
        ))
        children.append(subprocess.Popen(
            frontend, cwd=ROOT / "frontend", start_new_session=True, env=frontend_env,
        ))
        while all(child.poll() is None for child in children):
            time.sleep(0.2)
        return next((child.returncode for child in children if child.returncode), 1)
    except KeyboardInterrupt:
        return 0
    finally:
        for child in reversed(children):
            terminate(child)


if __name__ == "__main__":
    raise SystemExit(main())

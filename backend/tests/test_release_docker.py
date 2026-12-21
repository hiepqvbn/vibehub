import os
import subprocess
import sys
from hashlib import file_digest
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZipFile

import pytest
import yaml
from pydantic import SecretStr

from conftest import add, moderate, sign_in, transition
from test_managed_api import APPS, add_account, loopback_client
from test_studio_imports import API_PATH, APP_API, COMMIT_PATH, IMPORTS, METADATA, RELEASE_PATH, REPOSITORY_URL, mock_github, upstream_error
from test_studio_releases import PREPARED_MANIFEST, artifacts_path, github_artifact, github_run, run_path, source_pin

ROOT = Path(__file__).resolve().parents[2]
RELAY = os.environ.get("VIBEHUB_TEST_IMAGE")
pytestmark = pytest.mark.skipif(not RELAY, reason="Run make test-runtime with a reviewed local Python relay image.")

APP = """from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

data = Path('/data/notes/entry.txt')

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        if self.path == '/entry':
            self.wfile.write(data.read_bytes() if data.exists() else b'')

    def do_POST(self):
        data.write_bytes(self.rfile.read(int(self.headers['Content-Length'])))
        self.send_response(204)
        self.end_headers()

HTTPServer(('0.0.0.0', 8080), Handler).serve_forever()
"""


def git(repository, *args):
    return subprocess.check_output([
        "git", "-c", "user.name=VibeHub Test", "-c", "user.email=test@example.org", "-C", str(repository), *args,
    ])


def commit_fixture(repository, responses, manifest):
    (repository / "vibehub.yaml").write_text(manifest)
    git(repository, "add", ".")
    git(repository, "commit", "-qm", "Prepare fixture revision")
    commit = git(repository, "rev-parse", "HEAD").decode().strip()
    for path in ("vibehub.yaml", "Dockerfile", ".github/workflows/vibehub-package.yml"):
        responses[f"{API_PATH}/contents/{path}?ref={commit}"] = git(repository, "show", f"{commit}:{path}")
    responses[COMMIT_PATH] = commit.encode()
    return commit


def build_fixture(repository, output, workflow, architecture, commit, run_id, responses):
    temp = output / str(run_id)
    temp.mkdir()
    (temp / "vibehub-ci").symlink_to(sys.prefix, target_is_directory=True)
    shell = next(step["run"] for step in workflow["jobs"]["package"]["steps"] if step.get("id") == "build")
    subprocess.run(["bash", "-e", "-c", shell], cwd=repository, check=True, env={
        **os.environ, "PACKAGE_ARCH": architecture, "GITHUB_SHA": commit, "RUNNER_TEMP": str(temp),
        "GITHUB_REPOSITORY": METADATA["full_name"], "GITHUB_OUTPUT": str(temp / "outputs"),
    }, timeout=180)
    assert (temp / "outputs").read_text() == "created=true\n"
    archive = temp / "artifact.zip"
    with ZipFile(archive, "w") as package:
        package.write(temp / "vibehub-package" / "image.tar", "image.tar")
    with archive.open("rb") as file:
        digest = f"sha256:{file_digest(file, 'sha256').hexdigest()}"
    responses[run_path(commit)] = {"workflow_runs": [github_run(commit, run_id)]}
    responses[artifacts_path(run_id)] = {"artifacts": [
        github_artifact(digest=digest, artifact_id=run_id + 100, name=f"vibehub-{architecture}"),
    ]}
    return archive


def test_prepared_creator_repo_reaches_private_install_and_publication(settings, listing, monkeypatch):
    import requests

    from app.main import create_app
    from runtime_test_support import TestRuntime

    with TemporaryDirectory(prefix="vh043-", dir="/tmp") as directory:
        temp = Path(directory)
        local = settings.model_copy(update={
            "data_dir": temp, "database_url": SecretStr(str(settings.db_url)), "runtime_operator": "release-viber",
        })
        add_account(local, "release-viber", "user")
        runtime = TestRuntime(local, range(19760, 19800))
        label = f"io.vibehub.release-test={runtime.namespace}"
        repository = temp / "creator"
        (repository / ".github" / "workflows").mkdir(parents=True)
        workflow_file = (ROOT / "docs" / "creator-ci" / "vibehub-package.yml").read_text()
        (repository / ".github" / "workflows" / "vibehub-package.yml").write_text(workflow_file)
        workflow = yaml.safe_load(workflow_file)
        (repository / "Dockerfile").write_text(f"""FROM {RELAY}
LABEL {label}
COPY entry.py /fixture.py
USER root
RUN mkdir -p /data/notes && chown 10001:10001 /data/notes
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/python", "-B", "/fixture.py"]
""")
        (repository / "entry.py").write_text(APP)
        git(repository, "init", "-q", "-b", "main")
        responses = {API_PATH: METADATA, RELEASE_PATH: upstream_error(RELEASE_PATH, 404)}
        mock_github(monkeypatch, responses)
        config = {
            **os.environ, "VIBEHUB_DATA_DIR": directory, "VIBEHUB_PROFILE": "local", "VIBEHUB_LAN_IP": "",
            "VIBEHUB_DATABASE_URL": str(settings.db_url), "VIBEHUB_RUNTIME_OPERATOR": local.runtime_operator,
            "VIBEHUB_RUNTIME_DOCKER_SOCKET": str(local.runtime_docker_socket),
        }

        def terminal(*args, succeeds=True):
            result = subprocess.run([sys.executable, "-m", "runtime_agent", *map(str, args)], cwd=ROOT / "backend",
                                    env=config, capture_output=True, text=True, timeout=150)
            assert (result.returncode == 0) == succeeds, result.stdout + result.stderr
            return result.stdout if succeeds else result.stderr

        def preview(client):
            response = client.post(f"{IMPORTS}/github", json={"repository_url": REPOSITORY_URL})
            assert response.status_code == 200, response.text
            return response.json()

        app = create_app(local)
        try:
            with runtime.engine() as engine:
                arch = engine.architecture
            with runtime.running(), loopback_client(app) as creator, loopback_client(app) as admin, requests.Session() as browser:
                browser.trust_env = False
                sign_in(creator, "release-viber")
                sign_in(admin)
                bad = commit_fixture(repository, responses, PREPARED_MANIFEST.replace("egress: deny", "egress: allow"))
                blocked = preview(creator)
                assert blocked["source"]["commit"] == bad and blocked["report"]["status"] == "needs_attention"

                commit = commit_fixture(repository, responses, PREPARED_MANIFEST)
                prepared = preview(creator)
                assert prepared["source"]["commit"] == commit and prepared["source"]["build_issue"] is None
                draft = add(creator, {**listing, "name": "Release fixture", "source": source_pin(prepared)})
                path = f"{APP_API}/{draft['id']}"
                params = {"application_id": draft["id"]}
                assert admin.get(f"/api/v1/admin/apps/{draft['id']}").status_code == 404

                archive = build_fixture(repository, temp, workflow, arch, commit, 7, responses)
                assert creator.post(path + "/package/refresh").json()["build"]["status"] == "artifact_ready"
                assert "Local image sha256:" in terminal("stage-package", draft["slug"], archive)
                staged = creator.get(path).json()["package_release"]
                assert staged["status"] == "awaiting_approval"
                assert staged["stage"]["artifact"]["architecture"] == arch
                image = staged["stage"]["image_id"]
                assert creator.get(f"{APPS}/packages", params=params).json()["packages"] == []
                assert "exact staged local image ID" in terminal(
                    "approve-staged-package", draft["slug"], "--image", "changed:tag", "--relay-base", RELAY,
                    "--approve", succeeds=False,
                )
                terminal("approve-staged-package", draft["slug"], "--image", image, "--relay-base", RELAY, "--approve")
                [package] = creator.get(f"{APPS}/packages", params=params).json()["packages"]

                payload = {"package_id": package["id"], "install_key": str(uuid4())}
                assert admin.post(f"{APPS}/install", json=payload).status_code == 403
                copies = [creator.post(f"{APPS}/install", json={**payload, "install_key": str(uuid4()), "display_name": name})
                          for name in ("Fixture A", "Fixture B")]
                assert all(copy.status_code == 201 and copy.json()["managed"]["state"] == "running" for copy in copies), [
                    copy.text for copy in copies
                ]
                first, second = [f"{APPS}/{copy.json()['id']}" for copy in copies]
                assert admin.post(first + "/open").status_code == 404
                left, right = [creator.post(copy + "/open").json()["url"] for copy in (first, second)]
                assert left != right and left.startswith("http://localhost:") and right.startswith("http://localhost:")
                assert browser.post(left + "/entry", data=b"one private note", timeout=5).status_code == 204
                assert browser.get(right + "/entry", timeout=5).content == b""

                new_commit = commit_fixture(repository, responses, PREPARED_MANIFEST.replace('"1.2.0"', '"1.2.1"'))
                # Use the previously checked source data and the new immutable commit to select the next release.
                assert creator.put(path + "/package", json={**source_pin(prepared), "commit": new_commit}).status_code == 200
                newer = build_fixture(repository, temp, workflow, arch, new_commit, 9, responses)
                assert creator.post(path + "/package/refresh").json()["build"]["status"] == "artifact_ready"
                assert "ZIP does not match" in terminal("stage-package", draft["slug"], archive, succeeds=False)
                terminal("stage-package", draft["slug"], newer)
                release = creator.get(path).json()["package_release"]
                assert release["source"]["commit"] == new_commit and release["status"] == "awaiting_approval"
                assert release["stage"]["image_id"] != image
                options = creator.get(f"{APPS}/packages", params=params).json()
                assert [item["id"] for item in options["packages"]] == [package["id"]]
                assert creator.post(first + "/runtime/restart").json()["managed"]["state"] == "running"
                assert browser.get(left + "/entry", timeout=5).content == b"one private note"

                public = moderate(admin, transition(creator, draft, "submit"), "publish")
                assert public["package_release"]["status"] == "awaiting_approval"
                assert admin.get(f"/api/v1/apps/{draft['slug']}").status_code == 200
        finally:
            runtime.clean()
            with runtime.engine() as engine:
                for image in engine.client.images.list(filters={"label": label}):
                    engine.client.images.remove(image.id)

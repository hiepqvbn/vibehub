import os
import subprocess
import sys
from hashlib import file_digest
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZipFile

import pytest
import yaml
from pydantic import SecretStr

from conftest import add, moderate, sign_in, transition
from test_managed_api import APPS, add_account, loopback_client
from test_studio_imports import API_PATH, APP_API, COMMIT_PATH, IMPORTS, METADATA, RELEASE_PATH, REPOSITORY_URL, mock_github, upstream_error
from test_studio_releases import artifacts_path, github_artifact, github_run, run_path

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = Path(__file__).parent / "fixtures" / "counter-journal"
RELAY = os.environ.get("VIBEHUB_TEST_RELAY_IMAGE")
pytestmark = pytest.mark.skipif(not RELAY, reason="Run make test-runtime with a reviewed local Python relay image.")


def git(repository, *args):
    return subprocess.check_output([
        "git", "-c", "user.name=VibeHub Test", "-c", "user.email=test@example.org", "-C", str(repository), *args,
    ])


def commit_fixture(repository, responses, manifest):
    (repository / "vibehub.yaml").write_text(manifest)
    git(repository, "add", ".")
    git(repository, "commit", "-qm", "Prepare fixture revision")
    commit = git(repository, "rev-parse", "HEAD").decode().strip()
    responses[f"{API_PATH}/contents/vibehub.yaml?ref={commit}"] = git(repository, "show", f"{commit}:vibehub.yaml")
    for path in ("container/Journal.Dockerfile", ".github/workflows/vibehub-package.yml", "service"):
        kind = git(repository, "cat-file", "-t", f"{commit}:{path}").decode().strip()
        responses[f"{API_PATH}/contents/{path}?ref={commit}"] = {"type": {"tree": "dir", "blob": "file"}[kind]}
    responses[COMMIT_PATH] = commit.encode()
    responses[run_path(commit)] = {"workflow_runs": []}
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


def test_generic_creator_repo_installs_independent_copies_and_preserves_approved_revision(settings, listing, monkeypatch):
    import requests

    from app.main import create_app
    from runtime_test_support import TestRuntime

    with TemporaryDirectory(prefix="vh045-", dir="/tmp") as directory:
        temp = Path(directory)
        local = settings.model_copy(update={
            "data_dir": temp, "database_url": SecretStr(str(settings.db_url)), "runtime_operator": "release-operator",
            "runtime_gui_approval": True,
        })
        add_account(local, "release-operator", "admin")
        runtime = TestRuntime(local, range(19760, 19800))
        label = f"io.vibehub.release-test={runtime.namespace}"
        repository = temp / "creator"
        copytree(FIXTURE, repository)
        (repository / ".github" / "workflows").mkdir(parents=True)
        workflow_file = (ROOT / "docs" / "creator-ci" / "vibehub-package.yml").read_text()
        (repository / ".github" / "workflows" / "vibehub-package.yml").write_text(workflow_file)
        workflow = yaml.safe_load(workflow_file)
        with (repository / "container/Journal.Dockerfile").open("a") as file:
            file.write(f"\nLABEL {label}\n")
        manifest = (repository / "vibehub.yaml").read_text()
        git(repository, "init", "-q", "-b", "main")
        responses = {API_PATH: METADATA, RELEASE_PATH: upstream_error(RELEASE_PATH, 404)}
        mock_github(monkeypatch, responses)
        config = {
            **os.environ, "VIBEHUB_DATA_DIR": directory, "VIBEHUB_PROFILE": "local", "VIBEHUB_LAN_IP": "",
            "VIBEHUB_DATABASE_URL": str(settings.db_url), "VIBEHUB_RUNTIME_OPERATOR": local.runtime_operator,
            "VIBEHUB_RUNTIME_DOCKER_SOCKET": str(local.runtime_docker_socket), "VIBEHUB_RUNTIME_GUI_APPROVAL": "true",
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
                engine.image(RELAY)
            with runtime.running(), loopback_client(app) as creator, loopback_client(app) as admin, requests.Session() as browser:
                browser.trust_env = False
                sign_in(creator, "release-operator")
                sign_in(admin)
                bad = commit_fixture(repository, responses, manifest.replace("egress: deny", "egress: allow"))
                blocked = preview(creator)
                assert blocked["source"]["commit"] == bad and blocked["report"]["status"] == "needs_attention"

                commit = commit_fixture(repository, responses, manifest)
                prepared = preview(creator)
                assert prepared["source"]["commit"] == commit and prepared["source"]["build_issue"] is None
                draft = add(creator, {**listing, "name": "Counter Journal", "preview_id": prepared["preview_id"],
                                      "links": {"repository": REPOSITORY_URL}})
                path = f"{APP_API}/{draft['id']}"
                params = {"application_id": draft["id"]}
                assert admin.get(f"/api/v1/admin/apps/{draft['id']}").status_code == 404

                archive = build_fixture(repository, temp, workflow, arch, commit, 7, responses)
                assert creator.post(path + "/package/refresh").json()["build"]["status"] == "artifact_ready"
                command = ("stage-package", draft["slug"], archive, "--relay-base", RELAY)
                config["VIBEHUB_RUNTIME_GUI_APPROVAL"] = "false"
                assert "Enable VIBEHUB_RUNTIME_GUI_APPROVAL" in terminal(*command, succeeds=False)
                config["VIBEHUB_RUNTIME_GUI_APPROVAL"] = "true"
                assert "Open Admin Console" in terminal(*command)
                staged = creator.get(path).json()["package_release"]
                assert staged["status"] == "awaiting_approval"
                assert staged["browser_review_prepared"] is True
                assert staged["stage"]["artifact"]["architecture"] == arch
                image = staged["stage"]["image_id"]
                assert creator.get(f"{APPS}/packages", params=params).json()["packages"] == []
                assert "exact staged local image ID" in terminal(
                    "approve-staged-package", draft["slug"], "--image", "changed:tag", "--relay-base", RELAY,
                    "--approve", succeeds=False,
                )
                packages_api = "/api/v1/admin/packages"
                [candidate] = creator.get(packages_api).json()["candidates"]
                assert candidate["application"]["id"] == draft["id"] and candidate["can_install"]
                terminal(*command)
                assert creator.get(packages_api).json()["candidates"] == [candidate]
                review_path = f"{packages_api}/candidates/{candidate['id']}"
                snapshot = creator.get(review_path).json()
                assert snapshot["creator_build"] == {
                    "application_id": draft["id"], "repository_url": REPOSITORY_URL, "commit": commit,
                    "run_id": 7, "artifact_id": 107, "artifact_digest": staged["stage"]["artifact"]["digest"],
                }
                assert snapshot["image_id"] == image
                with runtime.engine() as engine:
                    assert snapshot["relay_image_id"] == engine.image(RELAY).id
                    assert not engine.client.containers.list(all=True, filters=runtime.filters)
                approval = {"confirmed": True, "review_token": snapshot["review_token"]}
                assert admin.post(review_path + "/approve", json=approval).status_code == 403
                assert creator.post(review_path + "/approve", json={**approval, "confirmed": False}).status_code == 422
                result = creator.post(review_path + "/approve", json=approval)
                assert result.status_code == 200, result.text
                assert creator.post(review_path + "/approve", json=approval).json()["id"] == result.json()["id"]
                assert creator.get(packages_api).json()["candidates"] == []
                ready = creator.get(path).json()["package_release"]
                assert ready["status"] == "approved" and ready["browser_review_prepared"] is False
                [package] = creator.get(f"{APPS}/packages", params=params).json()["packages"]
                assert package["id"] == result.json()["id"]
                assert package["app_id"] == "org.example.counter-journal" and package["version"] == "2.3.0"
                assert package["authentication"] == "none"
                with runtime.engine() as engine:
                    labels = engine.image(image).attrs["Config"]["Labels"]
                    assert labels["org.opencontainers.image.version"] == "2.3.0"
                    assert labels["io.vibehub.application.id"] == package["app_id"]
                other = add(creator, {"name": "Different application"})
                assert creator.get(f"{APPS}/packages", params={"application_id": other["id"]}).json()["packages"] == []

                payload = {"package_id": package["id"], "install_key": str(uuid4()), "application_id": draft["id"]}
                assert admin.post(f"{APPS}/install", json=payload).status_code == 403

                def install(name):
                    response = creator.post(f"{APPS}/install", json={**payload, "install_key": str(uuid4()), "display_name": name})
                    assert response.status_code == 201, response.text
                    copy = response.json()
                    assert copy["managed"]["state"] == "running" and copy["managed"]["health"] is True, copy
                    return f"{APPS}/{copy['id']}"

                def fixture_containers(engine):
                    return engine.client.containers.list(filters={"label": [*runtime.filters["label"], "io.vibehub.role=app"]})

                first = install("Journal A")
                assert admin.post(first + "/open").status_code == 404
                left = creator.post(first + "/open").json()["url"]
                assert browser.get(left + "/", timeout=5).text == "Counter Journal"
                assert browser.get(left + "/readyz", timeout=5).text == "ready"
                assert browser.get(left + "/api/health", timeout=5).status_code == 404
                assert browser.put(left + "/entry", data=b"one private note", timeout=5).status_code == 204
                assert creator.post(first + "/runtime/restart").json()["managed"]["state"] == "running"
                assert browser.get(left + "/entry", timeout=5).content == b"one private note"
                with runtime.engine() as engine:
                    [original] = fixture_containers(engine)
                    original_volume = original.attrs["Mounts"][0]["Name"]
                    assert original.attrs["Mounts"][0]["Destination"] == "/var/journal/entries"
                    assert original.attrs["Config"]["User"] == "10021:10021"
                    assert original.attrs["HostConfig"]["ReadonlyRootfs"]
                    assert not any((original.attrs["NetworkSettings"]["Ports"] or {}).values())

                second = install("Journal B")
                right = creator.post(second + "/open").json()["url"]
                assert left != right and left.startswith("http://localhost:") and right.startswith("http://localhost:")
                assert browser.get(right + "/entry", timeout=5).content == b""
                assert browser.put(right + "/entry", data=b"a different private note", timeout=5).status_code == 204
                assert creator.post(first + "/runtime/recreate").json()["managed"]["state"] == "running"
                assert browser.get(left + "/entry", timeout=5).content == b"one private note"
                assert browser.get(right + "/entry", timeout=5).content == b"a different private note"
                with runtime.engine() as engine:
                    containers = fixture_containers(engine)
                    assert len(containers) == 2 and original.id not in {container.id for container in containers}
                    assert len({container.attrs["Mounts"][0]["Name"] for container in containers}) == 2
                    assert original_volume in {container.attrs["Mounts"][0]["Name"] for container in containers}

                new_commit = commit_fixture(repository, responses, manifest.replace('"2.3.0"', '"2.3.1"'))
                latest = preview(creator)
                assert [target["id"] for target in latest["existing"]] == [draft["id"]]
                applied = creator.post(path + "/import", json={
                    "preview_id": latest["preview_id"], "revision": draft["revision"], "track_build": True,
                })
                assert applied.status_code == 200, applied.text
                assert applied.json()["source_repository"]["commit"] == new_commit
                assert applied.json()["version"] == draft["version"]
                newer = build_fixture(repository, temp, workflow, arch, new_commit, 9, responses)
                assert creator.post(path + "/package/refresh").json()["build"]["status"] == "artifact_ready"
                assert "ZIP does not match" in terminal("stage-package", draft["slug"], archive, succeeds=False)
                terminal("stage-package", draft["slug"], newer, "--relay-base", RELAY)
                [next_candidate] = creator.get(packages_api).json()["candidates"]
                assert next_candidate["id"] != candidate["id"]
                release = creator.get(path).json()["package_release"]
                assert release["source"]["commit"] == new_commit and release["status"] == "awaiting_approval"
                assert release["stage"]["image_id"] != image
                options = creator.get(f"{APPS}/packages", params=params).json()
                assert [item["id"] for item in options["packages"]] == [package["id"]]
                assert creator.post(first + "/runtime/restart").json()["managed"]["state"] == "running"
                assert browser.get(left + "/entry", timeout=5).content == b"one private note"

                public = moderate(admin, transition(creator, applied.json(), "submit"), "publish")
                assert public["package_release"]["status"] == "awaiting_approval"
                assert admin.get(f"/api/v1/apps/{draft['slug']}").status_code == 200
                assert creator.post(review_path + "/approve", json=approval).status_code == 409
                terminal("approve-staged-package", draft["slug"], "--image", release["stage"]["image_id"],
                         "--relay-base", RELAY, "--approve")
                approved = creator.get(f"{APPS}/packages", params=params).json()["packages"]
                assert {item["version"] for item in approved} == {"2.3.0", "2.3.1"}
                assert creator.get(packages_api).json()["candidates"] == []
        finally:
            runtime.clean()
            with runtime.engine() as engine:
                for image in engine.client.images.list(filters={"label": label}):
                    engine.client.images.remove(image.id)

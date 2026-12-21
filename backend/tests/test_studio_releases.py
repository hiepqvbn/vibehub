from uuid import uuid4

from app.services import github
from conftest import add, moderate, sign_in, transition
from test_managed_api import APPS, add_account, loopback_client
from test_studio_imports import (
    API_PATH, APP_API, COMMIT, COMMIT_PATH, IMPORTS, MANIFEST_PATH, METADATA, RELEASE_PATH,
    REPOSITORY_URL, VALID_MANIFEST, mock_github, upstream_error,
)

PREPARED_MANIFEST = VALID_MANIFEST.replace("  image: desk-notes:1.2.0", "  build:\n    context: .\n    dockerfile: Dockerfile")
ZIP_DIGEST = "sha256:" + "a" * 64


def run_path(commit):
    return f"{API_PATH}/actions/workflows/vibehub-package.yml/runs?head_sha={commit}&per_page=10"


def artifacts_path(run_id):
    return f"{API_PATH}/actions/runs/{run_id}/artifacts?per_page=30"


def github_run(commit, run_id=7, status="completed", conclusion="success", **overrides):
    return {"head_sha": commit, "id": run_id, "status": status, "conclusion": conclusion, "event": "push",
            "head_repository": {"full_name": METADATA["full_name"]}, **overrides}


def github_artifact(digest=ZIP_DIGEST, artifact_id=8, **overrides):
    return {"id": artifact_id, "name": "vibehub-arm64", "digest": digest, "expired": False, **overrides}


def source_files(commit, document):
    return {
        f"{API_PATH}/contents/vibehub.yaml?ref={commit}": document,
        f"{API_PATH}/contents/Dockerfile?ref={commit}": {"type": "file"},
        f"{API_PATH}/contents/.github/workflows/vibehub-package.yml?ref={commit}": {"type": "file"},
        run_path(commit): {"workflow_runs": []},
    }


def source_pin(preview):
    return {key: preview["source"][key] for key in ("repository_url", "commit", "profile")}


def test_creator_build_and_listing_reviews_are_independent(app, settings, listing, monkeypatch):
    add_account(settings, "creator-viber", "user")
    responses = {
        API_PATH: METADATA, COMMIT_PATH: COMMIT.encode(),
        RELEASE_PATH: upstream_error(RELEASE_PATH, 404),
        **source_files(COMMIT, PREPARED_MANIFEST.encode()),
    }
    calls = mock_github(monkeypatch, responses)
    with loopback_client(app) as creator, loopback_client(app) as admin, loopback_client(app) as guest:
        sign_in(creator, "creator-viber")
        sign_in(admin)
        preview = creator.post(f"{IMPORTS}/github", json={"repository_url": REPOSITORY_URL}).json()
        assert preview["source"]["commit"] == COMMIT and preview["source"]["build_issue"] is None
        assert creator.get(APP_API).json() == []
        # Moving the branch after preview cannot change the files fetched when saving.
        responses[COMMIT_PATH] = b"2" * 40
        draft = add(creator, {**listing, "source": source_pin(preview)})
        path = f"{APP_API}/{draft['id']}"
        admin_path = f"/api/v1/admin/apps/{draft['id']}"
        assert draft["package_release"]["source"]["commit"] == COMMIT
        assert [path for path, _ in calls].count(COMMIT_PATH) == 1
        assert [path for path, _ in calls].count(MANIFEST_PATH) == 2
        assert admin.get(admin_path).status_code == 404
        assert admin.put(path + "/package", json=source_pin(preview)).status_code == 404
        assert admin.post(path + "/package/refresh").status_code == 404
        assert guest.get(f"/api/v1/apps/{draft['slug']}").status_code == 404

        for run_status, conclusion, expected in (
            ("queued", None, "queued"), ("in_progress", None, "running"),
            ("completed", "failure", "failed"), ("completed", "success", "artifact_ready"),
        ):
            responses[run_path(COMMIT)] = {"workflow_runs": [
                github_run("2" * 40, 101, status="in_progress"),
                github_run(COMMIT, 102, head_repository={"full_name": "fork/desk-notes"}),
                github_run(COMMIT, 103, event="pull_request"),
                github_run(COMMIT, status=run_status, conclusion=conclusion),
            ]}
            responses[artifacts_path(7)] = {"artifacts": [
                github_artifact(), github_artifact(artifact_id=9, name="vibehub-amd64", expired=True),
                github_artifact(artifact_id=10, name="unrelated"),
            ]}
            result = creator.post(path + "/package/refresh")
            assert result.status_code == 200, result.text
            assert result.json()["build"]["status"] == expected
            assert result.json()["build"]["run_id"] == 7
        assert result.json()["build"]["artifacts"] == [{"id": 8, "architecture": "arm64", "digest": ZIP_DIGEST}]

        submitted = transition(creator, draft, "submit")
        shared = admin.get(admin_path).json()
        assert shared["status"] == "pending_review" and shared["package_release"]["status"] == "awaiting_image"
        reviewed = moderate(admin, submitted, "publish")
        assert reviewed["status"] == "published" and reviewed["package_release"]["status"] == "awaiting_image"
        public = guest.get(f"/api/v1/apps/{draft['slug']}").json()
        assert "package_release" not in public and COMMIT not in str(public)
        assert creator.post(f"{APPS}/install", json={"package_id": str(uuid4()), "install_key": str(uuid4())}).status_code == 403


def test_incompatible_commit_can_save_metadata_only(admin, monkeypatch):
    manifest = PREPARED_MANIFEST.replace("ingress: loopback", "ingress: instance_gateway")
    mock_github(monkeypatch, {
        API_PATH: METADATA, COMMIT_PATH: COMMIT.encode(),
        RELEASE_PATH: upstream_error(RELEASE_PATH, 404),
        **source_files(COMMIT, manifest.encode()),
    })
    preview = admin.post(f"{IMPORTS}/github", json={"repository_url": REPOSITORY_URL}).json()
    assert preview["source"]["commit"] == COMMIT and preview["source"]["build_issue"]
    assert preview["report"]["status"] == "needs_attention"
    result = admin.post(APP_API, json={**preview["draft"], "source": source_pin(preview)})
    assert result.status_code == 422
    assert all(app["name"] != preview["draft"]["name"] for app in admin.get(APP_API).json())
    assert add(admin, preview["draft"])["package_release"] is None


def test_build_inspection_reports_missing_and_incorrect_paths_together(admin, monkeypatch):
    dockerfile = f"{API_PATH}/contents/Dockerfile?ref={COMMIT}"
    workflow = f"{API_PATH}/contents/{github.WORKFLOW_PATH}?ref={COMMIT}"
    context = f"{API_PATH}/contents/service?ref={COMMIT}"
    calls = mock_github(monkeypatch, {
        API_PATH: METADATA, COMMIT_PATH: COMMIT.encode(),
        RELEASE_PATH: upstream_error(RELEASE_PATH, 404),
        MANIFEST_PATH: PREPARED_MANIFEST.replace("context: .", "context: service").encode(),
        dockerfile: upstream_error(dockerfile, 404), workflow: upstream_error(workflow, 404),
        context: {"type": "file"},
    })
    response = admin.post(f"{IMPORTS}/github", json={"repository_url": REPOSITORY_URL})
    assert response.status_code == 200, response.text
    preview = response.json()
    issues = {check["label"]: check for check in preview["report"]["checks"] if check["blocks"] == "creator_build"}
    assert {label: check["status"] for label, check in issues.items()} == {
        "Dockerfile": "missing", "Build context": "needs_attention", "GitHub Actions workflow": "missing",
    }
    assert all(check["action"] and check["why"] for check in issues.values())
    assert all((path, github.OBJECT_MEDIA) in calls for path in (dockerfile, workflow, context))
    assert not any("/actions/" in path for path, _media in calls)
    draft = add(admin, {**preview["draft"], "preview_id": preview["preview_id"]})
    assert draft["package_release"] is None
    result = admin.post(f"{APP_API}/{draft['id']}/import", json={
        "preview_id": preview["preview_id"], "revision": draft["revision"], "track_build": True,
    })
    assert result.status_code == 422


def test_reinspection_tracks_reviewed_snapshot_and_preserves_application_identity(admin, listing, monkeypatch):
    responses = {
        API_PATH: METADATA, COMMIT_PATH: COMMIT.encode(), RELEASE_PATH: upstream_error(RELEASE_PATH, 404),
        **source_files(COMMIT, PREPARED_MANIFEST.encode()),
    }
    calls = mock_github(monkeypatch, responses)

    def preview():
        response = admin.post(f"{IMPORTS}/github", json={"repository_url": REPOSITORY_URL})
        assert response.status_code == 200, response.text
        return response.json()

    original = preview()
    draft = add(admin, {**listing, "links": {"repository": REPOSITORY_URL}, "preview_id": original["preview_id"]})
    path = f"{APP_API}/{draft['id']}/import"
    next_commit = "2" * 40
    responses.update(source_files(next_commit, PREPARED_MANIFEST.replace('"1.2.0"', '"1.3.0"').encode()))
    responses[COMMIT_PATH] = next_commit.encode()
    responses[run_path(next_commit)] = {"workflow_runs": [github_run(next_commit, run_id=21)]}
    responses[artifacts_path(21)] = {"artifacts": [github_artifact()]}
    latest = preview()
    assert latest["existing"][0]["id"] == draft["id"]
    artifact = next(check for check in latest["report"]["checks"] if check["label"] == "Package artifacts")
    assert "arm64" in artifact["detail"] and "amd64" in artifact["action"]
    assert latest["report"]["build_run_id"] == 21
    calls_before_apply = calls.copy()
    result = admin.post(path, json={"preview_id": latest["preview_id"], "revision": draft["revision"], "track_build": True})
    assert result.status_code == 200, result.text
    assert calls == calls_before_apply
    saved = result.json()
    assert saved["id"] == draft["id"] and saved["slug"] == draft["slug"] and saved["version"] == draft["version"]
    assert saved["compatibility_report"]["commit"] == saved["package_release"]["source"]["commit"] == next_commit
    assert saved["package_release"]["build"]["artifacts"][0]["id"] == 8

    different = "3" * 40
    responses.update(source_files(different, PREPARED_MANIFEST.replace("org.example.desk-notes", "net.example.other-app").encode()))
    responses[COMMIT_PATH] = different.encode()
    conflict = admin.post(path, json={"preview_id": preview()["preview_id"], "revision": saved["revision"], "track_build": True})
    assert conflict.status_code == 409 and "app.id" in conflict.text
    assert admin.get(f"{APP_API}/{draft['id']}").json() == saved

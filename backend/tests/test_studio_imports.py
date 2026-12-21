import json
from io import BytesIO
from pathlib import Path
from urllib.error import HTTPError, URLError

import pytest

from app.services import github
from app.services.github import NoRedirect
from conftest import TEST_PASSWORD, make_client
from runtime_agent.manifest import MAX_MANIFEST_SIZE

IMPORTS = "/api/v1/manage/imports"
APP_API = "/api/v1/manage/apps"
REPOSITORY_URL = "https://github.com/example-org/desk-notes"
API_PATH = "/repos/example-org/desk-notes"
COMMIT = "1" * 40
COMMIT_PATH = f"{API_PATH}/commits/main"
MANIFEST_PATH = f"{API_PATH}/contents/vibehub.yaml?ref={COMMIT}"
RELEASE_PATH = f"{API_PATH}/releases/latest"
INVENTORY = Path(__file__).parent / "fixtures" / "inventory-v03.yaml"
VALID_MANIFEST = """spec_version: "0.1"
app:
  id: org.example.desk-notes
  name: Desk Notes
  version: "1.2.0"
  description: A personal notebook.
package:
  architectures: [arm64, amd64]
  image: desk-notes:1.2.0
http:
  internal_port: 8080
  health_path: /health
storage:
  - name: notes
    path: /data/notes
network:
  ingress: loopback
  egress: deny
authentication:
  mode: standalone
capabilities: [health]
"""
METADATA = {
    "id": 123456,
    "private": False,
    "full_name": "Example-Org/desk-notes",
    "default_branch": "main",
    "name": "desk-notes",
    "description": "Organize notes for a home office.",
    "homepage": "https://notes.example.org",
    "license": {"spdx_id": "MIT"},
    "topics": ["notebooks", "organization"],
}


def mock_github(monkeypatch, responses):
    calls = []

    def open_request(request, *, timeout):
        assert request.full_url.startswith("https://api.github.com/")
        assert request.get_method() == "GET"
        assert timeout == 5
        headers = {key.lower(): value for key, value in request.header_items()}
        assert headers["x-github-api-version"] == github.API_VERSION
        assert "authorization" not in headers
        path = request.full_url.removeprefix("https://api.github.com")
        calls.append((path, headers["accept"]))
        result = responses[path]
        if isinstance(result, Exception):
            raise result
        return BytesIO(result if isinstance(result, bytes) else json.dumps(result).encode())

    monkeypatch.setattr(github.opener, "open", open_request)
    return calls


def upstream_error(path, status, headers=None):
    return HTTPError(github.API_ORIGIN + path, status, "", headers or {}, BytesIO(b"private-upstream-body"))


def test_authenticated_github_import_previews_and_keeps_review_explicit(client, app, monkeypatch):
    calls = mock_github(monkeypatch, {
        API_PATH: METADATA,
        COMMIT_PATH: COMMIT.encode(),
        MANIFEST_PATH: VALID_MANIFEST.encode(),
        RELEASE_PATH: {"tag_name": "v1.3.0", "html_url": REPOSITORY_URL + "/releases/tag/v1.3.0"},
    })
    assert client.post(f"{IMPORTS}/github", json={"repository_url": REPOSITORY_URL}).status_code == 401
    assert client.post(f"{IMPORTS}/manifest", json={"content": VALID_MANIFEST}).status_code == 401
    assert calls == []

    with make_client(app) as viber:
        sign_up = viber.post("/api/v1/auth/register", json={
            "username": "import-owner", "display_name": "Import Owner", "password": TEST_PASSWORD,
            "confirm_password": TEST_PASSWORD,
        })
        assert sign_up.status_code == 201
        assert viber.post(f"{IMPORTS}/github", json={"repository_url": REPOSITORY_URL},
                          headers={"Origin": "https://other.example.org"}).status_code == 403
        response = viber.post(f"{IMPORTS}/github", json={"repository_url": REPOSITORY_URL + ".git/"})
        assert response.status_code == 200, response.text
        preview = response.json()
        assert calls == [
            (API_PATH, github.JSON_MEDIA), (COMMIT_PATH, github.SHA_MEDIA), (MANIFEST_PATH, github.RAW_MEDIA),
            (RELEASE_PATH, github.JSON_MEDIA),
        ]
        assert preview["source"]["commit"] == COMMIT
        assert "build recipe" in preview["source"]["build_issue"]
        assert preview["homepage"] == "https://notes.example.org/"
        draft = preview["draft"]
        assert draft["name"] == "Desk Notes"
        assert draft["license"] == "MIT" and draft["version"] == "1.2.0"
        assert preview["repository"] == {
            "repository_url": REPOSITORY_URL, "repository_id": 123456, "commit": COMMIT,
            "manifest_version": "1.2.0", "release_tag": "v1.3.0",
        }
        assert draft["tags"] == ["notebooks", "organization"]
        assert draft["links"]["repository"] == REPOSITORY_URL
        assert draft["links"]["download"] == REPOSITORY_URL + "/releases/tag/v1.3.0"
        assert draft["links"]["live"] is None
        report = preview["report"]
        assert report["status"] == "ready_for_review"
        assert report["manifest"]["version"] == "1.2.0"
        assert report["manifest"]["storage_paths"] == ["/data/notes"]
        assert report["commit"] == COMMIT
        assert {check["group"] for check in report["checks"]} == {"application", "build", "runtime", "verification"}
        assert all(check["status"] == "unverified" for check in report["checks"] if check["group"] == "verification")
        assert next(check for check in report["checks"] if check["label"] == "GitHub build recipe")["blocks"] == "creator_build"
        assert viber.get(APP_API).json() == []
        created = viber.post(APP_API, json={**draft, "preview_id": preview["preview_id"]})
        assert created.status_code == 201
        assert created.json()["visibility"] == "private"
        assert created.json()["source_repository"] == preview["repository"]
        assert client.get("/api/v1/apps/desk-notes").status_code == 404


def test_offline_import_checks_policy_and_shares_the_inventory_profile(admin, monkeypatch):
    calls = mock_github(monkeypatch, {})
    private_manifest = VALID_MANIFEST.replace(
        "  description: A personal notebook.", "  description: A personal notebook.\n  repository: https://github.com/local-owner/private-notes",
    )
    offline = admin.post(f"{IMPORTS}/manifest", json={"content": private_manifest}).json()
    assert offline["draft"]["name"] == "Desk Notes"
    assert offline["draft"]["links"]["repository"] is None
    assert "local-owner" not in json.dumps(offline)
    assert offline["report"]["status"] == "ready_for_review"

    inventory = INVENTORY.read_text()
    declared = admin.post(f"{IMPORTS}/manifest", json={"content": inventory}).json()
    reviewed = admin.post(f"{IMPORTS}/manifest", json={"content": inventory, "profile": "inventory-v03"}).json()
    assert declared["report"]["status"] == "needs_attention"
    assert reviewed["report"]["status"] == "ready_for_review"
    assert reviewed["report"]["manifest"]["declared_authentication"] == "standalone"
    assert reviewed["report"]["manifest"]["runtime_authentication"] == "none"

    with_secret = VALID_MANIFEST + "configuration:\n  - key: SERVICE_SECRET\n    required: true\n    secret: true\n"
    unresolved = admin.post(f"{IMPORTS}/manifest", json={"content": with_secret}).json()
    assert unresolved["report"]["status"] == "needs_attention"
    secret = next(check for check in unresolved["report"]["checks"] if check["label"] == "Required secrets")
    assert secret["status"] == "unsupported" and secret["blocks"] == "installation"
    assert secret["action"] and secret["why"]
    assert calls == []


@pytest.mark.parametrize("content", [
    VALID_MANIFEST.replace("version: \"1.2.0\"", "version: 1"),
    VALID_MANIFEST.replace("name: Desk Notes", "name: *missing"),
    VALID_MANIFEST + "DO_NOT_ECHO_FIXTURE: fictional-test-value\n",
    VALID_MANIFEST + "---\nother-document: true\n",
    "x: " + "é" * (MAX_MANIFEST_SIZE // 2),
])
def test_invalid_manifest_has_diagnostics_without_creating_draft(admin, content):
    result = admin.post(f"{IMPORTS}/manifest", json={"content": content})
    assert result.status_code == 200
    preview = result.json()
    assert preview["draft"] is None and preview["report"]["manifest"] is None
    assert preview["report"]["status"] == "needs_attention"
    assert preview["report"]["checks"][0]["detail"]
    assert "DO_NOT_ECHO_FIXTURE" not in result.text and "fictional-test-value" not in result.text


@pytest.mark.parametrize("url", [
    "http://github.com/example-org/desk-notes",
    "https://github.com.example.org/example-org/desk-notes",
    "https://github.com@example.org/example-org/desk-notes",
    "https://127.0.0.1/example-org/desk-notes",
    "https://github.com/example-org/..",
    "https://github.com/example-org/desk-notes/tree/main",
    "https://github.com/example-org/desk-notes?token=fixture",
])
def test_github_preview_rejects_non_repository_urls_before_fetch(admin, monkeypatch, url):
    calls = mock_github(monkeypatch, {})
    response = admin.post(f"{IMPORTS}/github", json={"repository_url": url})
    assert response.status_code == 422
    assert calls == [] and "token=fixture" not in response.text


def test_github_keeps_useful_preview_when_optional_data_is_missing(admin, monkeypatch):
    mock_github(monkeypatch, {
        API_PATH: {**METADATA, "homepage": "http://127.0.0.1:8080", "license": None},
        COMMIT_PATH: COMMIT.encode(),
        MANIFEST_PATH: upstream_error(MANIFEST_PATH, 404),
        RELEASE_PATH: {"tag_name": "2.0.0", "html_url": "https://github.com/other/repo/releases/tag/2.0.0"},
    })
    result = admin.post(f"{IMPORTS}/github", json={"repository_url": REPOSITORY_URL})
    assert result.status_code == 200
    preview = result.json()
    assert preview["report"]["status"] == "missing"
    check = next(check for check in preview["report"]["checks"] if check["key"] == "manifest")
    assert check["status"] == "missing" and check["action"] and check["blocks"] == "installation"
    assert preview["homepage"] is None
    assert preview["draft"]["links"]["download"] is None
    assert preview["draft"]["license"] == preview["draft"]["version"] == ""
    assert preview["notices"]


def test_github_stops_optional_requests_after_rate_limit(admin, monkeypatch):
    calls = mock_github(monkeypatch, {
        API_PATH: METADATA, COMMIT_PATH: COMMIT.encode(),
        MANIFEST_PATH: upstream_error(MANIFEST_PATH, 403, {"X-RateLimit-Remaining": "0"}),
    })
    result = admin.post(f"{IMPORTS}/github", json={"repository_url": REPOSITORY_URL})
    assert result.status_code == 200
    assert result.json()["report"]["status"] == "unavailable"
    assert result.json()["draft"]["links"]["repository"] == REPOSITORY_URL
    assert "rate limited" in result.json()["report"]["checks"][0]["detail"]
    assert [path for path, _media in calls] == [API_PATH, COMMIT_PATH, MANIFEST_PATH]
    assert "private-upstream-body" not in result.text


@pytest.mark.parametrize(("error", "status"), [
    (upstream_error(API_PATH, 404), 404),
    (upstream_error(API_PATH, 302, {"Location": "https://elsewhere.example.org/"}), 502),
    (upstream_error(API_PATH, 429, {"Retry-After": "60"}), 429),
    (URLError("backend socket detail"), 503),
])
def test_github_reports_remote_failure_with_sanitized_messages(admin, monkeypatch, error, status):
    calls = mock_github(monkeypatch, {API_PATH: error})
    assert any(isinstance(handler, NoRedirect) for handler in github.opener.handlers)
    response = admin.post(f"{IMPORTS}/github", json={"repository_url": REPOSITORY_URL})
    assert response.status_code == status
    assert len(calls) == 1
    assert "private-upstream-body" not in response.text and "backend socket detail" not in response.text


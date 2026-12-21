import json
import re
from dataclasses import dataclass
from http.client import HTTPException
from pathlib import PurePosixPath
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from pydantic import ValidationError

from app.core.errors import Problem
from app.package_schemas import BuildArtifact, BuildProgress, CommitSha
from app.schemas import Links, public_url
from runtime_agent.manifest import Architecture, MAX_MANIFEST_SIZE

API_ORIGIN = "https://api.github.com"
API_VERSION = "2026-03-10"
JSON_MEDIA = "application/vnd.github+json"
RAW_MEDIA = "application/vnd.github.raw+json"
OBJECT_MEDIA = "application/vnd.github.object+json"
SHA_MEDIA = "application/vnd.github.sha"
MAX_JSON_SIZE = 1024 * 1024
REPOSITORY_PATH = r"(?P<owner>[A-Za-z0-9][A-Za-z0-9-]{0,38})/(?P<name>[A-Za-z0-9_.-]{1,104})"
WORKFLOW_FILE = "vibehub-package.yml"
WORKFLOW_PATH = f".github/workflows/{WORKFLOW_FILE}"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


opener = build_opener(ProxyHandler({}), NoRedirect())


@dataclass(frozen=True)
class RepositoryRef:
    owner: str
    name: str

    @property
    def path(self) -> str:
        return f"/repos/{self.owner}/{self.name}"

    @property
    def url(self) -> str:
        return f"https://github.com/{self.owner}/{self.name}"

    @property
    def key(self) -> str:
        return f"{self.owner}/{self.name}".casefold()


@dataclass(frozen=True)
class Repository:
    ref: RepositoryRef
    name: str
    description: str
    homepage: str | None
    license: str
    topics: list[str]
    default_branch: str | None
    id: int | None


@dataclass(frozen=True)
class Release:
    url: str
    tag: str | None


def repository_ref(url: str) -> RepositoryRef:
    match = re.fullmatch(r"https://github\.com/" + REPOSITORY_PATH + r"/?", url.strip(), flags=re.IGNORECASE | re.ASCII)
    if match:
        name = match["name"]
        if name.casefold().endswith(".git"):
            name = name[:-4]
        if name not in {"", ".", ".."} and len(name) <= 100:
            return RepositoryRef(match["owner"].lower(), name.lower())
    raise Problem(422, "Enter a GitHub repository address like https://github.com/owner/repository.")


def read_document(path: str, media_type: str, limit: int) -> bytes | None:
    # Only callers that build fixed API paths from RepositoryRef may use this transport.
    request = Request(API_ORIGIN + path, headers={
        "Accept": media_type,
        "User-Agent": "VibeHub-Local-Studio",
        "X-GitHub-Api-Version": API_VERSION,
    })
    try:
        with opener.open(request, timeout=5) as response:
            return response.read(limit + 1)
    except HTTPError as error:
        headers = error.headers or {}
        error.close()
        if error.code == 404:
            return None
        if error.code == 429 or (
            error.code == 403 and (headers.get("X-RateLimit-Remaining") == "0" or headers.get("Retry-After"))
        ):
            raise Problem(429, "GitHub’s public API is rate limited. Try again later.") from None
        if 300 <= error.code < 400:
            raise Problem(502, "GitHub redirected the request. Try the repository’s current GitHub address.") from None
        raise Problem(502, "GitHub could not provide this information right now.") from None
    except (URLError, OSError, HTTPException):
        raise Problem(503, "GitHub is unreachable from this VibeHub server. Try again or inspect a local manifest.") from None


def read_json(path: str, *, media_type: str = JSON_MEDIA) -> dict | None:
    response = read_document(path, media_type, MAX_JSON_SIZE)
    if response is None:
        return None
    if len(response) > MAX_JSON_SIZE:
        raise Problem(502, "GitHub returned more metadata than Studio can preview.")
    try:
        payload = json.loads(response)
    except (ValueError, RecursionError):
        raise Problem(502, "GitHub returned metadata that Studio could not read.") from None
    if not isinstance(payload, dict):
        raise Problem(502, "GitHub returned metadata that Studio could not read.")
    return payload


def trimmed(value: object, length: int) -> str:
    return " ".join(value.split())[:length].rstrip() if isinstance(value, str) else ""


def homepage_url(value: object) -> str | None:
    if not isinstance(value, str) or not value.strip() or len(value) > 2048:
        return None
    try:
        validated = public_url(value)
    except ValueError:
        return None
    parts = urlsplit(validated)
    return validated if not (parts.query or parts.fragment) else None


def repository(ref: RepositoryRef) -> Repository:
    data = read_json(ref.path)
    if data is None or data.get("private") is not False:
        raise Problem(404, "Public GitHub repository unavailable. Use a local manifest for a private app.")
    full_name = data.get("full_name")
    if not isinstance(full_name, str) or full_name.casefold() != f"{ref.owner}/{ref.name}".casefold():
        raise Problem(502, "GitHub returned metadata for a different repository.")
    license_data = data.get("license")
    license_name = trimmed(license_data.get("spdx_id"), 80) if isinstance(license_data, dict) else ""
    raw_topics = data.get("topics")
    topics = []
    if isinstance(raw_topics, list):
        topics = [item for item in raw_topics if isinstance(item, str) and re.fullmatch(r"[a-z0-9-]{1,40}", item)]
    branch = data.get("default_branch")
    if not isinstance(branch, str) or len(branch) > 250 or branch in {"", ".", ".."}:
        branch = None
    return Repository(
        ref=ref, name=trimmed(data.get("name"), 90) or ref.name[:90],
        description=trimmed(data.get("description"), 6000), homepage=homepage_url(data.get("homepage")),
        license="" if license_name == "NOASSERTION" else license_name, topics=topics[:12], default_branch=branch,
        id=data["id"] if positive_id(data.get("id")) else None,
    )


def latest_release(ref: RepositoryRef) -> Release | None:
    data = read_json(ref.path + "/releases/latest")
    if data is None or data.get("draft") is True or data.get("prerelease") is True:
        return None
    link = data.get("html_url")
    if not isinstance(link, str):
        return None
    try:
        links = Links(repository=ref.url, download=link)
    except ValidationError:
        return None
    tag = data.get("tag_name")
    if links.download is None:
        return None
    return Release(url=links.download, tag=tag if isinstance(tag, str) and 0 < len(tag) <= 250 else None)


def default_commit(repo: Repository) -> str | None:
    if repo.default_branch is None:
        return None
    data = read_document(f"{repo.ref.path}/commits/{quote(repo.default_branch, safe='')}", SHA_MEDIA, 41)
    if data is not None and re.fullmatch(rb"[0-9a-f]{40}", data.strip()):
        return data.strip().decode("ascii")
    return None


def contents_path(ref: RepositoryRef, path: str, commit: CommitSha) -> str:
    return f"{ref.path}/contents/{quote(path, safe='/')}?ref={commit}"


def content_kind(ref: RepositoryRef, path: str, commit: CommitSha) -> str | None:
    data = read_json(contents_path(ref, str(PurePosixPath(path)), commit), media_type=OBJECT_MEDIA)
    if data is None:
        return None
    if data.get("type") == "dir" or isinstance(data.get("entries"), list):
        return "directory"
    return "file" if data.get("type") == "file" else "other"


def manifest_document(ref: RepositoryRef, commit: CommitSha) -> bytes | None:
    return read_document(contents_path(ref, "vibehub.yaml", commit), RAW_MEDIA, MAX_MANIFEST_SIZE)


def positive_id(value: object) -> bool:
    return type(value) is int and 0 < value < 2**63


def run_belongs_to(run: dict, ref: RepositoryRef, commit: CommitSha) -> bool:
    head = run.get("head_repository")
    name = head.get("full_name") if isinstance(head, dict) else None
    return (
        run.get("head_sha") == commit and positive_id(run.get("id"))
        and run.get("event") in ("push", "workflow_dispatch")
        and isinstance(name, str) and name.casefold() == f"{ref.owner}/{ref.name}".casefold()
    )


def build_progress(ref: RepositoryRef, commit: CommitSha, architectures: list[Architecture]) -> BuildProgress:
    data = read_json(f"{ref.path}/actions/workflows/{WORKFLOW_FILE}/runs?head_sha={commit}&per_page=10")
    runs = data.get("workflow_runs") if data else []
    if not isinstance(runs, list):
        raise Problem(502, "GitHub returned build information that Studio could not read.")
    run = max((item for item in runs if isinstance(item, dict) and run_belongs_to(item, ref, commit)),
              default=None, key=lambda item: item["id"])
    if run is None:
        return BuildProgress()
    run_id = run["id"]
    if run.get("status") != "completed":
        return BuildProgress(status="running" if run.get("status") == "in_progress" else "queued", run_id=run_id)
    if run.get("conclusion") != "success":
        return BuildProgress(status="failed", run_id=run_id)
    artifacts = build_artifacts(ref, run_id, architectures)
    return BuildProgress(status="artifact_ready" if artifacts else "artifact_missing", run_id=run_id, artifacts=artifacts)


def build_artifacts(ref: RepositoryRef, run_id: int, architectures: list[Architecture]) -> list[BuildArtifact]:
    data = read_json(f"{ref.path}/actions/runs/{run_id}/artifacts?per_page=30")
    artifacts = data.get("artifacts") if data else []
    if not isinstance(artifacts, list):
        raise Problem(502, "GitHub returned artifact information that Studio could not read.")
    builds = []
    for arch in architectures:
        matches = [item for item in artifacts if isinstance(item, dict) and item.get("name") == f"vibehub-{arch}"
                   and item.get("expired") is False]
        if len(matches) == 1 and positive_id(matches[0].get("id")):
            item = matches[0]
            digest = item.get("digest")
            if isinstance(digest, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
                builds.append(BuildArtifact(id=item["id"], architecture=arch, digest=digest))
    return builds

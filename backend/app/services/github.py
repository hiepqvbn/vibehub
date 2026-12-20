import json
import re
from dataclasses import dataclass
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from pydantic import ValidationError

from app.core.errors import Problem
from app.schemas import Links, public_url
from runtime_agent.manifest import MAX_MANIFEST_SIZE

API_ORIGIN = "https://api.github.com"
API_VERSION = "2026-03-10"
JSON_MEDIA = "application/vnd.github+json"
RAW_MEDIA = "application/vnd.github.raw+json"
MAX_JSON_SIZE = 1024 * 1024
REPOSITORY_PATH = r"(?P<owner>[A-Za-z0-9][A-Za-z0-9-]{0,38})/(?P<name>[A-Za-z0-9_.-]{1,104})"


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


@dataclass(frozen=True)
class Repository:
    ref: RepositoryRef
    name: str
    description: str
    homepage: str | None
    license: str
    topics: list[str]


@dataclass(frozen=True)
class Release:
    url: str
    version: str


def repository_ref(url: str) -> RepositoryRef:
    match = re.fullmatch(r"https://github\.com/" + REPOSITORY_PATH + r"/?", url, flags=re.IGNORECASE | re.ASCII)
    if match:
        name = match["name"].removesuffix(".git")
        if name not in {"", ".", ".."} and len(name) <= 100:
            return RepositoryRef(match["owner"], name)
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


def read_json(path: str) -> dict | None:
    response = read_document(path, JSON_MEDIA, MAX_JSON_SIZE)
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
    return Repository(
        ref=ref, name=trimmed(data.get("name"), 90) or ref.name[:90],
        description=trimmed(data.get("description"), 6000), homepage=homepage_url(data.get("homepage")),
        license="" if license_name == "NOASSERTION" else license_name, topics=topics[:12],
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
    version = trimmed(data.get("tag_name"), 41)
    if links.download is None:
        return None
    return Release(url=links.download, version=version if len(version) <= 40 else "")


def manifest_document(ref: RepositoryRef) -> bytes | None:
    return read_document(ref.path + "/contents/vibehub.yaml", RAW_MEDIA, MAX_MANIFEST_SIZE)

"""Terminal staging of a creator's GitHub Actions image archive."""

import json
import re
import shutil
import tarfile
import zipfile
from hashlib import file_digest
from pathlib import Path
from tempfile import TemporaryFile

from sqlalchemy import select

from app import repositories as repo
from app.core.config import Settings
from app.core.errors import Problem
from app.db.database import engine_for, session_factory
from app.models import Application, StudioRelease
from app.package_schemas import BuildProgress, StagedImage, StagedImageRecord
from app.services import package_links

from . import preparation
from .docker_host import DOCKER_ERRORS, local_engine, operation_error
from .manifest import parse_manifest
from .protocol import AgentError, CreatorBuild
from .store import Approval, Store

INVALID_ARCHIVE = "Expected a single untagged Docker image archive from the creator workflow."
MAX_ARCHIVE_METADATA = 64 * 1024


def tar_json(tar: tarfile.TarFile, path: str):
    entry = tar.getmember(path)
    if not entry.isfile() or entry.size > MAX_ARCHIVE_METADATA:
        raise ValueError(INVALID_ARCHIVE)
    with tar.extractfile(entry) as item:
        return json.load(item)


def archive_config(image_file) -> dict:
    try:
        with tarfile.open(fileobj=image_file, mode="r:") as tar:
            names = tar.getnames()
            if len(names) != len(set(names)):
                raise ValueError(INVALID_ARCHIVE)
            [image] = tar_json(tar, "manifest.json")
            if image.get("RepoTags") or ("repositories" in names and tar_json(tar, "repositories")):
                raise ValueError(INVALID_ARCHIVE)
            if "index.json" in names:
                [descriptor] = tar_json(tar, "index.json")["manifests"]
                annotations = descriptor.get("annotations") or {}
                if {"org.opencontainers.image.ref.name", "io.containerd.image.name"} & annotations.keys():
                    raise ValueError(INVALID_ARCHIVE)
            config_path = image["Config"]
            if not re.fullmatch(r"(?:blobs/sha256/)?[0-9a-f]{64}(?:\.json)?", config_path):
                raise ValueError(INVALID_ARCHIVE)
            return tar_json(tar, config_path)
    except (tarfile.TarError, ValueError, AttributeError, KeyError, TypeError, RecursionError):
        raise AgentError(422, INVALID_ARCHIVE) from None


def validate_source(config: dict, release: StudioRelease, architecture: str) -> None:
    if (not isinstance(config, dict) or config.get("os") != "linux" or config.get("architecture") != architecture):
        raise AgentError(422, f"The workflow archive needs a single Linux {architecture} image.")
    image_config = config.get("config") or {}
    labels = image_config.get("Labels") if isinstance(image_config, dict) else None
    source = labels.get("org.opencontainers.image.source") if isinstance(labels, dict) else None
    if (not isinstance(source, str) or source.casefold() != release.repository_url.casefold()
            or labels.get("org.opencontainers.image.revision") != release.commit
            or labels.get("io.vibehub.manifest.digest") != release.manifest_digest):
        raise AgentError(409, "The workflow image does not match the pinned repository, commit, and manifest.")


def stage_archive(settings: Settings, release: StudioRelease, store: Store, archive_path: Path) -> StagedImage:
    manifest = parse_manifest(release.manifest_document)
    build = BuildProgress.model_validate(release.build)
    if build.status != "artifact_ready" or build.run_id is None:
        raise AgentError(409, "Refresh a successful creator build with a downloadable artifact in Studio first.")
    with local_engine(settings.runtime_docker_socket, timeout=120) as engine:
        artifact = next((item for item in build.artifacts if item.architecture == engine.architecture), None)
        if artifact is None:
            raise AgentError(409, f"The creator build has no downloadable Linux {engine.architecture} artifact.")
        with archive_path.open("rb") as archive, TemporaryFile(dir=store.directory) as image_file:
            if f"sha256:{file_digest(archive, 'sha256').hexdigest()}" != artifact.digest:
                raise AgentError(409, "The ZIP does not match the artifact digest recorded for this build and architecture.")
            archive.seek(0)
            try:
                with zipfile.ZipFile(archive) as package:
                    if package.namelist() != ["image.tar"]:
                        raise AgentError(422, INVALID_ARCHIVE)
                    with package.open("image.tar") as image:
                        shutil.copyfileobj(image, image_file)
            except (zipfile.BadZipFile, NotImplementedError, RuntimeError):
                raise AgentError(422, INVALID_ARCHIVE) from None
            image_file.seek(0)
            validate_source(archive_config(image_file), release, engine.architecture)
            image_file.seek(0)
            images = engine.client.images.load(image_file)
        if len(images) != 1:
            raise AgentError(422, INVALID_ARCHIVE)
        image = engine.inspect_application(manifest, release.profile, images[0].id)
        validate_source({"os": image.attrs["Os"], "architecture": image.attrs["Architecture"],
                         "config": image.attrs["Config"]}, release, engine.architecture)
        return StagedImage(run_id=build.run_id, artifact=artifact, image_id=image.id)


def inspect_staged_image(settings: Settings, release: StudioRelease, stage: StagedImage, slug: str, relay: str) -> Approval:
    manifest = parse_manifest(release.manifest_document)
    with local_engine(settings.runtime_docker_socket) as engine:
        approval = engine.approve(manifest, release.profile, stage.image_id, relay, slug, artifact_digest=stage.artifact.digest)
    if approval.image_id != stage.image_id or approval.architecture != stage.artifact.architecture:
        raise AgentError(409, "The local image no longer matches the staged image ID and architecture.")
    return approval


def stage_release(settings: Settings, release: StudioRelease, store: Store, slug: str, archive: Path,
                  relay: str | None) -> StagedImageRecord:
    staged = stage_archive(settings, release, store, archive)
    previous = StagedImageRecord.model_validate(release.staged_image) if release.staged_image else None
    same_image = previous is not None and previous.model_dump(exclude={"candidate_id"}) == staged.model_dump()
    candidate_id = previous.candidate_id if same_image else None
    if relay is not None:
        proposal = inspect_staged_image(settings, release, staged, slug, relay)
        source = CreatorBuild(
            application_id=release.application_id, repository_url=release.repository_url, commit=release.commit,
            run_id=staged.run_id, artifact_id=staged.artifact.id, artifact_digest=staged.artifact.digest,
        )
        candidate_id = preparation.enqueue(store, proposal, release.manifest_digest, creator_build=source,
                                           previous_id=candidate_id).id
    result = StagedImageRecord(**staged.model_dump(), candidate_id=candidate_id)
    release.staged_image = result.model_dump(mode="json", exclude_none=True)
    if not same_image:
        release.approved_package_id = None
    return result


def run(settings: Settings, command: str, slug: str, *, archive: Path | None = None, image=None, relay=None) -> None:
    if settings.lan_ip is not None:
        raise AgentError(403, "Use the loopback-only local catalog to stage or approve a creator build.")
    if command == "stage-package" and relay is not None and not settings.runtime_gui_approval:
        raise AgentError(403, "Enable VIBEHUB_RUNTIME_GUI_APPROVAL before preparing a creator build for browser review.")
    store = Store(settings.runtime_directory)
    engine = engine_for(settings)
    try:
        with store.lock("staging"), session_factory(engine)() as db:
            release = db.scalar(select(StudioRelease).join(Application).where(
                Application.slug == slug, Application.status != "archived",
            ))
            if release is None:
                raise AgentError(404, "No creator build is tracked for this listing. Check its Studio slug.")
            if command == "stage-package":
                stage = stage_release(settings, release, store, slug, archive, relay)
                repo.commit(db)
                print(f"Staged {slug} at {release.commit} · Linux {stage.artifact.architecture}")
                print(f"Manifest {release.manifest_digest}\nLocal image {stage.image_id}")
                if relay is not None:
                    print(f"Open Admin Console → Packages to review the prepared build ({stage.candidate_id}).")
            else:
                if release.staged_image is None:
                    raise AgentError(409, "Stage the creator’s artifact before approving it.")
                stage = StagedImage.model_validate(release.staged_image)
                if image != stage.image_id:
                    raise AgentError(409, "Pass the exact staged local image ID shown in Studio.")
                package = store.register(inspect_staged_image(settings, release, stage, slug, relay))
                release.staged_image = stage.model_dump(mode="json")
                release.approved_package_id = package.id
                package_links.link(db, package.id, release.application_id)
                print(f"Approved {slug} at {release.commit} · Linux {package.architecture}")
                print(f"Application image {package.image_id}\nRelay base {package.relay_image_id}")
    except DOCKER_ERRORS as error:
        raise operation_error(error) from None
    except Problem as error:
        raise AgentError(error.status, error.detail) from None
    finally:
        engine.dispose()

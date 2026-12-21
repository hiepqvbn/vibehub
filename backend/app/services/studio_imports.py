from dataclasses import dataclass, replace
from hashlib import sha256
from threading import Lock
from time import monotonic
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy import or_
from sqlalchemy.orm import Session, selectinload

from app import repositories as repo
from app.core.errors import Problem
from app.import_schemas import ApplyImport, ImportPreview, ImportTarget
from app.models import Application, ApplicationSource, StudioRelease, User
from app.package_schemas import BuildProgress, SourcePreview
from app.schemas import AppInput, Links
from app.source_schemas import CompatibilityCheck, CompatibilityReport, RepositorySource
from app.services import compatibility, creator_builds, github
from runtime_agent.manifest import Manifest, Profile, parse_manifest


@dataclass(frozen=True)
class InspectedSource:
    source: SourcePreview
    report: CompatibilityReport
    document: bytes | None = None
    manifest: Manifest | None = None
    build: BuildProgress | None = None


@dataclass(frozen=True)
class Preview:
    result: ImportPreview
    prepared: InspectedSource | None = None


class PreviewStore:
    """Short-lived owner-scoped previews for the local web process."""

    def __init__(self):
        self.entries: dict[UUID, tuple[int, float, Preview]] = {}
        self.lock = Lock()

    def add(self, owner: User, preview: Preview) -> UUID:
        with self.lock:
            if len(self.entries) >= 64:
                del self.entries[next(iter(self.entries))]
            key = uuid4()
            self.entries[key] = (owner.id, monotonic() + 15 * 60, preview)
            return key

    def get(self, owner: User, key: UUID) -> Preview:
        with self.lock:
            entry = self.entries.get(key)
        if entry and entry[0] == owner.id and entry[1] > monotonic():
            return entry[2]
        raise Problem(404, "This import preview is unavailable. Inspect the application again.")


def local_preview(document: str, profile: Profile) -> ImportPreview:
    report, manifest = compatibility.inspect_manifest(document, profile)
    draft = None
    if manifest is not None:
        recipe = manifest.package.build
        detail = (f"Review Dockerfile {recipe.dockerfile} and build context {recipe.context} in your checkout."
                  if recipe else "Ask the operator to inspect a local image matching the manifest.")
        report.checks.append(CompatibilityCheck(group="build", label="Local package", status="unverified", detail=detail))
        description = manifest.app.description or ""
        draft = AppInput(
            name=manifest.app.name, short_description=description[:180], description=description,
            version=manifest.app.version, license=manifest.app.license or "",
        )
    return ImportPreview(draft=draft, report=report)


def inspect_github_commit(ref: github.RepositoryRef, commit: str, profile: Profile) -> InspectedSource:
    source = SourcePreview(repository_url=ref.url, commit=commit, profile=profile)
    document = github.manifest_document(ref, commit)
    if document is None:
        source.build_issue = "This commit needs a root vibehub.yaml."
        report = compatibility.incomplete_report(profile, "missing", CompatibilityCheck(
            key="manifest", label="Manifest validity", status="missing", detail=source.build_issue,
            why="VibeHub needs a versioned contract to review a container for local installation.",
            action="Add vibehub.yaml at the repository root. Copy the integration prompt for the contract and workflow.",
            blocks="installation",
        ))
        report.commit = commit
        return InspectedSource(source, report)

    report, manifest = compatibility.inspect_manifest(document, profile)
    report.commit = commit
    if manifest is None or report.status != "ready_for_review":
        source.build_issue = "Resolve the manifest compatibility findings before tracking a build."
    if manifest is not None:
        source.manifest_digest = f"sha256:{sha256(document).hexdigest()}"
        files = creator_builds.inspect_files(ref, commit, manifest.package.build)
        report.checks.extend(files)
        if source.build_issue is None:
            source.build_issue = next((check.detail for check in files if check.blocks), None)
    return InspectedSource(source, report, document, manifest)


def github_preview(ref: github.RepositoryRef, profile: Profile) -> Preview:
    repository = github.repository(ref)
    ref = repository.ref
    source = None
    manifest = None
    release = None
    prepared = None
    notices = []
    can_check_release = True
    commit = None
    try:
        commit = github.default_commit(repository)
        if commit is not None:
            source = SourcePreview(repository_url=ref.url, commit=commit, profile=profile)
            inspected = inspect_github_commit(ref, commit, profile)
            source, report, manifest = inspected.source, inspected.report, inspected.manifest
            if source.build_issue is None and manifest is not None:
                prepared = inspected
                try:
                    build = github.build_progress(ref, commit, manifest.package.architectures)
                except Problem as error:
                    can_check_release = error.status not in {429, 503}
                    report.checks.append(CompatibilityCheck(
                        group="build", label="Package artifacts", status="unverified", detail=error.detail,
                        action="Recheck compatibility or refresh the tracked build when GitHub is available.",
                    ))
                else:
                    prepared = replace(prepared, build=build)
                    report.build_run_id = build.run_id
                    report.checks.append(creator_builds.artifacts_check(build, manifest.package.architectures))
        else:
            report = compatibility.incomplete_report(profile, "unavailable", CompatibilityCheck(
                label="Repository commit", status="unverified", detail="GitHub did not provide an exact default-branch commit.",
                action="Check that the repository has a default branch with a commit, then recheck compatibility.",
                blocks="creator_build",
            ))
    except Problem as error:
        can_check_release = error.status not in {429, 503}
        if source is not None:
            source.build_issue = error.detail
        report = compatibility.incomplete_report(profile, "unavailable", CompatibilityCheck(
            key="manifest", label="Repository manifest", status="unverified", detail=error.detail,
            action="Recheck GitHub when available or inspect a local copy of the manifest.", blocks="creator_build",
        ))
        report.commit = commit

    report.checks.append(CompatibilityCheck(
        label="Source repository", status="passed",
        detail="Studio read this public repository at the pinned commit." if report.status != "unavailable"
        else "Studio read public repository metadata. The source inspection is incomplete.",
    ))
    if source and source.build_issue and manifest is not None:
        report.checks.append(CompatibilityCheck(group="build", label="Package artifacts", status="unverified",
                                               detail="Resolve the manifest or build findings before checking the workflow run."))

    if can_check_release:
        try:
            release = github.latest_release(ref)
        except Problem as error:
            notices.append(error.detail)
        else:
            if release is None:
                notices.append("GitHub returned no usable full release for the draft download link.")

    application = manifest.app if manifest is not None else None
    description = repository.description or (application.description if application else None) or ""
    return Preview(ImportPreview(
        draft=AppInput(
            name=application.name if application else repository.name,
            short_description=description[:180], description=description,
            license=repository.license or (application.license if application else None) or "",
            version=application.version if application else "",
            links=Links(repository=ref.url, download=release.url if release else None), tags=repository.topics,
        ),
        homepage=repository.homepage, report=report, notices=notices, source=source,
        repository=RepositorySource(
            repository_id=repository.id, repository_url=ref.url, commit=commit,
            manifest_version=application.version if application else None,
            release_tag=release.tag if release else None,
        ),
    ), prepared)


def existing_repository(app: Application) -> str | None:
    if app.source:
        return app.source.repository_url
    if app.package_release:
        return app.package_release.repository_url
    return app.links.get("repository")


def matches_repository(app: Application, source: RepositorySource) -> bool:
    if app.source and app.source.repository_id is not None and source.repository_id is not None:
        return app.source.repository_id == source.repository_id
    current = existing_repository(app)
    if current is None:
        return False
    try:
        return github.repository_ref(current).key == github.repository_ref(source.repository_url).key
    except Problem:
        return False


def targets(db: Session, actor: User, result: ImportPreview) -> tuple[list[ImportTarget], list[ImportTarget]]:
    if result.repository is None:
        return [], []
    source = result.repository
    matching_sources = [ApplicationSource.repository_key == github.repository_ref(source.repository_url).key]
    if source.repository_id is not None:
        matching_sources.append(ApplicationSource.repository_id == source.repository_id)
    apps = db.scalars(repo.studio_apps(actor).where(or_(
        Application.source.has(or_(*matching_sources)), ~Application.source.has(),
    )).options(
        selectinload(Application.source), selectinload(Application.package_release),
    ).order_by(Application.name, Application.id))
    existing = []
    linkable = []
    for app in apps:
        target = ImportTarget(id=app.id, name=app.name, status=app.status)
        if matches_repository(app, source):
            existing.append(target)
        elif existing_repository(app) is None and app.status in {"draft", "rejected"}:
            linkable.append(target)
    return existing, linkable


def save_report(app: Application, result: ImportPreview) -> None:
    app.compatibility_report = result.report.model_dump(mode="json")
    source = result.repository
    if source is None:
        return
    values = source.model_dump()
    values["repository_key"] = github.repository_ref(source.repository_url).key
    if app.source is None:
        app.source = ApplicationSource(**values)
    else:
        if source.repository_id is None:
            values["repository_id"] = app.source.repository_id
        for field, value in values.items():
            setattr(app.source, field, value)


def tracked_release(preview: Preview) -> StudioRelease | None:
    prepared = preview.prepared
    if prepared is None:
        return None
    return StudioRelease(
        repository_url=prepared.source.repository_url, commit=prepared.source.commit, profile=prepared.source.profile,
        manifest_digest=prepared.source.manifest_digest, manifest_document=prepared.document,
        build=prepared.build.model_dump(mode="json") if prepared.build else {},
    )


def track_release(app: Application, candidate: StudioRelease) -> StudioRelease:
    release = app.package_release
    if release is None:
        app.package_release = candidate
        return candidate
    if (release.repository_url, release.commit, release.profile) == (
        candidate.repository_url, candidate.commit, candidate.profile,
    ):
        return release
    if parse_manifest(release.manifest_document).app.id != parse_manifest(candidate.manifest_document).app.id:
        raise Problem(409, "Keep the existing app.id to track a new release of this application. Use a separate listing for a different app.")
    release.repository_url = candidate.repository_url
    release.commit = candidate.commit
    release.profile = candidate.profile
    release.manifest_document = candidate.manifest_document
    release.manifest_digest = candidate.manifest_digest
    release.build = candidate.build
    release.staged_image = None
    release.approved_package_id = None
    return release


def apply(db: Session, app: Application, payload: ApplyImport, preview: Preview) -> None:
    result = preview.result
    if app.status == "archived":
        raise Problem(409, "Restore this listing before updating its compatibility report.")
    if result.repository and not matches_repository(app, result.repository):
        if existing_repository(app) or not payload.link_repository or app.status not in {"draft", "rejected"}:
            raise Problem(409, "Choose a listing for this repository, or explicitly link an unlinked draft.")
    if payload.track_build:
        candidate = tracked_release(preview)
        if candidate is None:
            raise Problem(422, "Resolve the compatibility and build-file findings before tracking this commit.")
        track_release(app, candidate)
    if payload.fields:
        if app.status not in {"draft", "rejected"}:
            raise Problem(409, "Save the report by itself while this listing is published or in review.")
        if result.draft is None:
            raise Problem(422, "This preview has no listing metadata to apply.")
        links = dict(app.links)
        for field in payload.fields:
            if field in {"repository", "download"}:
                value = getattr(result.draft.links, field)
                if value:
                    links[field] = value
            else:
                value = getattr(result.draft, field)
                if value:
                    setattr(app, field, value)
        try:
            if links != app.links:
                app.links = Links.model_validate(links).model_dump(mode="json")
        except ValidationError:
            raise Problem(422, "The selected links conflict with the current distribution options. Review them in Studio.") from None
        app.status = "draft"
        app.visibility = "private"
        app.review_note = ""
    save_report(app, result)
    app.revision += 1
    repo.commit(db)

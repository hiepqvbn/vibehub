from dataclasses import dataclass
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
from app.package_schemas import SourcePreview
from app.schemas import AppInput, Links
from app.source_schemas import CompatibilityCheck, CompatibilityReport, ManifestSummary, RepositorySource
from app.services import github
from runtime_agent.manifest import Manifest, ManifestError, Profile, parse_manifest


@dataclass(frozen=True)
class InspectedSource:
    source: SourcePreview
    report: CompatibilityReport
    document: bytes | None = None
    manifest: Manifest | None = None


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


def inspect_manifest(document: str | bytes, profile: Profile) -> tuple[CompatibilityReport, Manifest | None]:
    try:
        manifest = parse_manifest(document)
    except ManifestError as error:
        return CompatibilityReport(profile=profile, status="needs_attention", checks=[
            CompatibilityCheck(label="Manifest validation", status="needs_attention", detail=str(error)),
        ]), None

    checks = [CompatibilityCheck(
        label="Manifest validation", status="passed", detail=f"Valid VibeHub manifest version {manifest.spec_version}.",
    )]
    runtime_authentication = None
    try:
        runtime_authentication = manifest.local_authentication(profile)
    except ManifestError as error:
        checks.append(CompatibilityCheck(label="Runtime profile", status="needs_attention", detail=str(error)))
    else:
        checks.append(CompatibilityCheck(
            label="Runtime profile", status="passed",
            detail="The declared ingress, egress, and authentication satisfy this manifest profile.",
        ))
    if any(variable.secret and variable.required for variable in manifest.configuration):
        checks.append(CompatibilityCheck(
            label="Required secrets", status="needs_attention",
            detail="The local runtime cannot supply required secret variables. Review how the app obtains them.",
        ))
    elif any(variable.required for variable in manifest.configuration):
        checks.append(CompatibilityCheck(
            label="Required configuration", status="unverified",
            detail="Required variables need usable non-secret defaults in the reviewed image.",
        ))
    checks.extend([
        CompatibilityCheck(label="Package image", status="unverified",
                           detail="Review a local image for engine architecture, non-root user, port, and storage defaults."),
        CompatibilityCheck(label="Managed installation", status="unverified",
                           detail="Verify readiness and storage persistence on a disposable installation after image approval."),
    ])
    return CompatibilityReport(
        profile=profile, status="needs_attention" if any(check.status == "needs_attention" for check in checks) else "ready_for_review",
        manifest=ManifestSummary(
            spec_version=manifest.spec_version, application_id=manifest.app.id, version=manifest.app.version,
            artifact="image" if manifest.package.image else "recipe", architectures=manifest.package.architectures,
            internal_port=manifest.http.internal_port, health_path=manifest.http.health_path,
            storage_paths=[volume.path for volume in manifest.storage], ingress=manifest.network.ingress,
            egress=manifest.network.egress, declared_authentication=manifest.authentication.mode,
            runtime_authentication=runtime_authentication,
        ), checks=checks,
    ), manifest


def local_preview(document: str, profile: Profile) -> ImportPreview:
    report, manifest = inspect_manifest(document, profile)
    draft = None
    if manifest is not None:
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
        return InspectedSource(source, CompatibilityReport(profile=profile, status="missing", checks=[
            CompatibilityCheck(label="Repository manifest", status="unverified", detail=source.build_issue),
        ]))

    report, manifest = inspect_manifest(document, profile)
    if manifest is None or report.status != "ready_for_review":
        source.build_issue = "Resolve the manifest compatibility findings before tracking a build."
    else:
        source.manifest_digest = f"sha256:{sha256(document).hexdigest()}"
        recipe = manifest.package.build
        try:
            if recipe is None:
                source.build_issue = "Declare package.build in vibehub.yaml to use the creator CI workflow."
            elif github.contents(ref, recipe.dockerfile, commit) is None:
                source.build_issue = "The manifest’s Dockerfile was not found at this commit."
            elif github.contents(ref, github.WORKFLOW_PATH, commit) is None:
                source.build_issue = f"Add {github.WORKFLOW_PATH} to build this commit in GitHub Actions."
        except Problem as error:
            source.build_issue = error.detail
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
            if source.build_issue is None:
                prepared = inspected
        else:
            report = CompatibilityReport(profile=profile, status="unavailable", checks=[
                CompatibilityCheck(label="Repository commit", status="unverified",
                                   detail="GitHub did not provide an exact commit for the default branch."),
            ])
    except Problem as error:
        can_check_release = error.status not in {429, 503}
        if source is not None:
            source.build_issue = error.detail
        report = CompatibilityReport(profile=profile, status="unavailable", checks=[
            CompatibilityCheck(label="Repository manifest", status="unverified", detail=error.detail),
        ])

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
    )


def apply(db: Session, app: Application, payload: ApplyImport, result: ImportPreview) -> None:
    if app.status == "archived":
        raise Problem(409, "Restore this listing before updating its compatibility report.")
    if result.repository and not matches_repository(app, result.repository):
        if existing_repository(app) or not payload.link_repository or app.status not in {"draft", "rejected"}:
            raise Problem(409, "Choose a listing for this repository, or explicitly link an unlinked draft.")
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

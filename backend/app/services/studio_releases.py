from sqlalchemy.orm import Session

from app import repositories as repo
from app.core.errors import Problem
from app.models import Application, StudioRelease
from app.package_schemas import BuildProgress, ReleaseView, SourcePin, SourcePreview, StagedImage, StagedImageRecord
from app.services import github, studio_imports
from runtime_agent.manifest import parse_manifest


def release_view(release: StudioRelease) -> ReleaseView:
    stage = StagedImageRecord.model_validate(release.staged_image) if release.staged_image else None
    return ReleaseView(
        source=SourcePreview(repository_url=release.repository_url, commit=release.commit, profile=release.profile,
                             manifest_digest=release.manifest_digest),
        manifest=parse_manifest(release.manifest_document), build=BuildProgress.model_validate(release.build),
        stage=StagedImage.model_validate(stage.model_dump()) if stage else None, status=release.status,
        browser_review_prepared=bool(stage and stage.candidate_id and release.status == "awaiting_approval"),
    )


def prepare(pin: SourcePin) -> StudioRelease:
    ref = github.repository_ref(pin.repository_url)
    github.repository(ref)
    snapshot = studio_imports.inspect_github_commit(ref, pin.commit, pin.profile)
    if snapshot.source.build_issue:
        raise Problem(422, snapshot.source.build_issue)
    return StudioRelease(
        repository_url=ref.url, commit=pin.commit, profile=pin.profile,
        manifest_document=snapshot.document, manifest_digest=snapshot.source.manifest_digest, build={},
    )


def set_source(db: Session, app: Application, pin: SourcePin) -> ReleaseView:
    if app.status == "archived":
        raise Problem(409, "Restore this listing before tracking a build.")
    ref = github.repository_ref(pin.repository_url)
    current = studio_imports.existing_repository(app)
    if current and github.repository_ref(current).key != ref.key:
        raise Problem(409, "Track a build from the repository associated with this listing.")
    release = app.package_release
    if (release is None or release.repository_url.casefold() != ref.url.casefold()
            or release.commit != pin.commit or release.profile != pin.profile):
        release = studio_imports.track_release(app, prepare(pin))
        repo.commit(db)
    return release_view(release)


def refresh(db: Session, app: Application) -> ReleaseView:
    release = app.package_release
    if release is None:
        raise Problem(404, "No creator build is tracked for this listing.")
    if app.status == "archived":
        raise Problem(409, "Restore this listing before refreshing its build.")
    ref = github.repository_ref(release.repository_url)
    manifest = parse_manifest(release.manifest_document)
    result = github.build_progress(ref, release.commit, manifest.package.architectures)
    release.build = result.model_dump(mode="json")
    repo.commit(db)
    return release_view(release)

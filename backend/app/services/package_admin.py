from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy import or_, select, text
from sqlalchemy.orm import Session, selectinload

from app import repositories as repo
from app.core.errors import Problem
from app.import_schemas import ImportTarget
from app.models import Application, StudioRelease, User
from app.package_schemas import StagedImageRecord
from app.schemas import Input
from app.services import managed, package_links
from runtime_agent.protocol import (
    AgentError, ApproveCandidate, CandidateSummary, Candidates, Digest, InspectPackage, LocalAgent, PackageReview,
    PackageSummary, Query,
)


class AssociationInput(Input):
    application_id: int = Field(gt=0)
    confirmed: Literal[True]


class CandidateApprovalInput(Input):
    review_token: Digest
    confirmed: Literal[True]


class ApprovedRow(PackageSummary):
    application: ImportTarget | None = None
    associated: bool
    legacy: bool


class PreparedRow(CandidateSummary):
    application: ImportTarget | None = None
    can_install: bool = False


class PackageConsole(BaseModel):
    enabled: bool = False
    reason: str | None = None
    approved_packages: int | None = None
    packages: list[ApprovedRow] = Field(default_factory=list)
    candidates: list[PreparedRow] = Field(default_factory=list)
    applications: list[ImportTarget] = Field(default_factory=list)
    gui_approval: bool = False


def association_scope(actor: User):
    return select(Application).where(Application.status != "archived",
                                     or_(Application.creator_id == actor.id, Application.visibility == "catalog"))


def prepared_rows(candidates: Candidates, apps: dict[int, Application], actor: User) -> list[PreparedRow]:
    rows = []
    for item in candidates.items:
        if item.application_id is None:
            rows.append(PreparedRow(**item.model_dump()))
            continue
        app = apps.get(item.application_id)
        release = app.package_release if app else None
        stage = release.staged_image if release else None
        if (not stage or stage.get("candidate_id") != str(item.id)
                or (item.approved_package_id is not None and release.approved_package_id == item.approved_package_id)):
            continue
        rows.append(PreparedRow(
            **item.model_dump(), application=ImportTarget(id=app.id, name=app.name, status=app.status),
            can_install=app.creator_id == actor.id or app.status == "published",
        ))
    return rows


def console(db: Session, actor: User, access: managed.Access) -> PackageConsole:
    if reason := access.restriction:
        return PackageConsole(reason=reason)
    try:
        result = managed.fetch_packages(access)
    except AgentError as error:
        return PackageConsole(enabled=True, reason=error.detail)
    candidates = Candidates(enabled=False)
    candidate_error = None
    if access.settings.runtime_gui_approval:
        try:
            candidates = access.require().call(Query(operation="candidates"), Candidates)
        except AgentError as error:
            candidate_error = error.detail
    scope = association_scope(actor).order_by(Application.name, Application.id)
    if any(item.application_id is not None for item in candidates.items):
        scope = scope.options(selectinload(Application.package_release))
    visible = {app.id: app for app in db.scalars(scope)}
    apps = {id: ImportTarget(id=id, name=app.name, status=app.status) for id, app in visible.items()}
    assignments = package_links.targets(db, result.packages)
    explicit = package_links.explicit_targets(db, result.packages)
    approved = [item for item in result.packages if not item.staged or item.id in assignments]
    return PackageConsole(
        enabled=True, reason=result.availability.reason or candidate_error, approved_packages=len(approved),
        packages=[ApprovedRow(
            **package.model_dump(), application=apps.get(assignments.get(package.id)),
            associated=package.id in explicit, legacy=package.id in assignments and package.id not in explicit,
        ) for package in approved],
        candidates=prepared_rows(candidates, visible, actor), applications=list(apps.values()), gui_approval=candidates.enabled,
    )


def require_gui(access: managed.Access) -> LocalAgent:
    agent = access.require()
    if not access.settings.runtime_gui_approval:
        raise Problem(403, "Package approval in VibeHub is disabled on this Mac.")
    return agent


def inspect(access: managed.Access, id: UUID) -> PackageReview:
    agent = access.require()
    try:
        return agent.call(InspectPackage(operation="inspect_package", id=id), PackageReview)
    except AgentError as error:
        raise Problem(error.status, error.detail) from None


def current_release(db: Session, actor: User, review: PackageReview, *, lock: bool = False) -> StudioRelease:
    source = review.creator_build
    scope = association_scope(actor)
    if lock:
        scope = scope.with_for_update(of=Application)
    app = repo.require_listing(db, scope, source.application_id)
    release = db.get(StudioRelease, app.id, with_for_update=lock)
    staged = StagedImageRecord.model_validate(release.staged_image) if release and release.staged_image else None
    if (not staged or staged.candidate_id != review.id or staged.image_id != review.image_id
            or staged.run_id != source.run_id or staged.artifact.id != source.artifact_id
            or staged.artifact.digest != source.artifact_digest or staged.artifact.architecture != review.architecture
            or release.repository_url != source.repository_url or release.commit != source.commit
            or release.manifest_digest != review.manifest_digest or release.profile != review.profile):
        raise Problem(409, "This creator build changed. Review the current prepared package in Admin Console.")
    return release


def candidate_review(db: Session, actor: User, agent: LocalAgent, id: UUID) -> PackageReview:
    try:
        review = agent.call(InspectPackage(operation="inspect_candidate", id=id), PackageReview)
    except AgentError as error:
        raise Problem(error.status, error.detail) from None
    if review.creator_build:
        current_release(db, actor, review)
    return review


def inspect_candidate(db: Session, actor: User, access: managed.Access, id: UUID) -> PackageReview:
    return candidate_review(db, actor, require_gui(access), id)


def approve(db: Session, actor: User, access: managed.Access, id: UUID, payload: CandidateApprovalInput) -> PackageReview:
    agent = require_gui(access)
    review = candidate_review(db, actor, agent, id)
    if review.review_token != payload.review_token:
        raise Problem(409, "The prepared package changed. Review the manifest and exact images again.")
    try:
        approval = agent.call(ApproveCandidate(id=id, **payload.model_dump()), PackageReview, timeout=35)
    except AgentError as error:
        raise Problem(error.status, error.detail) from None
    if review.creator_build:
        # The agent approval is idempotent and stays unavailable for install until the catalog link commits.
        db.rollback()
        if db.get_bind().dialect.name == "sqlite":
            db.execute(text("BEGIN IMMEDIATE"))
        release = current_release(db, actor, review, lock=True)
        release.approved_package_id = approval.id
        package_links.link(db, approval.id, release.application_id)
    return approval


def associate(db: Session, actor: User, access: managed.Access, id: UUID, payload: AssociationInput) -> ImportTarget:
    access.require()
    app = repo.require_listing(db, association_scope(actor), payload.application_id)
    try:
        packages = managed.fetch_packages(access)
    except AgentError as error:
        raise Problem(error.status, error.detail) from None
    package = next((item for item in packages.packages if item.id == id), None)
    if package is None:
        raise Problem(404, "This package is not locally approved.")
    if package.staged and package_links.targets(db, [package]).get(id) != app.id:
        raise Problem(409, "Approve this creator build for its tracked listing first.")
    if package.catalog_slug and package.catalog_slug != app.slug and db.scalar(
        select(Application.id).where(Application.slug == package.catalog_slug)
    ) is not None:
        raise Problem(409, "This package was approved for a different listing.")
    package_links.link(db, id, app.id)
    return ImportTarget(id=app.id, name=app.name, status=app.status)

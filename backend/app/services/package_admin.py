from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app import repositories as repo
from app.core.errors import Problem
from app.import_schemas import ImportTarget
from app.models import Application, User
from app.schemas import Input
from app.services import managed, package_links
from runtime_agent.protocol import (
    AgentError, ApproveCandidate, CandidateSummary, Candidates, Digest, InspectPackage, PackageReview,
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


class PackageConsole(BaseModel):
    enabled: bool = False
    reason: str | None = None
    approved_packages: int | None = None
    packages: list[ApprovedRow] = Field(default_factory=list)
    candidates: list[CandidateSummary] = Field(default_factory=list)
    applications: list[ImportTarget] = Field(default_factory=list)
    gui_approval: bool = False


def association_scope(actor: User):
    return select(Application).where(Application.status != "archived",
                                     or_(Application.creator_id == actor.id, Application.visibility == "catalog"))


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
    apps = [ImportTarget(id=app.id, name=app.name, status=app.status) for app in db.scalars(
        association_scope(actor).order_by(Application.name, Application.id)
    )]
    by_id = {app.id: app for app in apps}
    assignments = package_links.targets(db, result.packages)
    explicit = package_links.explicit_targets(db, result.packages)
    return PackageConsole(
        enabled=True, reason=result.availability.reason or candidate_error, approved_packages=len(result.packages),
        packages=[ApprovedRow(
            **package.model_dump(), application=by_id.get(assignments.get(package.id)),
            associated=package.id in explicit, legacy=package.id in assignments and package.id not in explicit,
        ) for package in result.packages],
        candidates=candidates.items, applications=apps, gui_approval=candidates.enabled,
    )


def inspect(access: managed.Access, id: UUID, *, candidate: bool = False) -> PackageReview:
    agent = access.require()
    if candidate and not access.settings.runtime_gui_approval:
        raise Problem(403, "Package approval in VibeHub is disabled on this Mac.")
    try:
        return agent.call(InspectPackage(operation="inspect_candidate" if candidate else "inspect_package", id=id),
                          PackageReview)
    except AgentError as error:
        raise Problem(error.status, error.detail) from None


def approve(access: managed.Access, id: UUID, payload: CandidateApprovalInput) -> PackageReview:
    agent = access.require()
    if not access.settings.runtime_gui_approval:
        raise Problem(403, "Package approval in VibeHub is disabled on this Mac.")
    try:
        return agent.call(ApproveCandidate(id=id, **payload.model_dump()), PackageReview, timeout=35)
    except AgentError as error:
        raise Problem(error.status, error.detail) from None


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
    if package.catalog_slug and package.catalog_slug != app.slug and db.scalar(
        select(Application.id).where(Application.slug == package.catalog_slug)
    ) is not None:
        raise Problem(409, "This package was approved for a different listing.")
    package_links.link(db, id, app.id)
    return ImportTarget(id=app.id, name=app.name, status=app.status)

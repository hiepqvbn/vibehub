from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import repositories as repo
from app.core.errors import Problem
from app.models import Application, ApplicationPackage, StudioRelease
from runtime_agent.protocol import PackageSummary


def associated_applications(db: Session) -> set[int]:
    return set(db.scalars(select(ApplicationPackage.application_id).distinct()))


def explicit_targets(db: Session, packages: list[PackageSummary]) -> dict[UUID, int]:
    ids = [package.id for package in packages]
    return dict(db.execute(select(ApplicationPackage.package_id, ApplicationPackage.application_id)
                           .where(ApplicationPackage.package_id.in_(ids))).all()) if ids else {}


def targets(db: Session, packages: list[PackageSummary]) -> dict[UUID, int]:
    linked = explicit_targets(db, packages)
    legacy_slugs = {package.catalog_slug for package in packages if package.catalog_slug and package.id not in linked}
    if not legacy_slugs:
        return linked
    legacy = {slug: (app_id, approved_id) for slug, app_id, approved_id in db.execute(
        select(Application.slug, Application.id, StudioRelease.approved_package_id)
        .outerjoin(StudioRelease).where(Application.slug.in_(legacy_slugs))
    )}
    for package in packages:
        if package.id in linked or package.catalog_slug not in legacy:
            continue
        app_id, approved_id = legacy[package.catalog_slug]
        if not package.staged or approved_id == package.id:
            linked[package.id] = app_id
    return linked


def link(db: Session, package_id: UUID, application_id: int) -> None:
    current = db.get(ApplicationPackage, package_id)
    if current is None:
        db.add(ApplicationPackage(package_id=package_id, application_id=application_id))
    elif current.application_id != application_id:
        raise Problem(409, "This package has already been associated with another listing.")
    repo.commit(db, "This package was associated while you were reviewing it. Reload Packages and check the listing.")

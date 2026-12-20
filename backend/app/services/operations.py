from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import repositories as repo
from app.models import AppInstance, Application, User
from app.services import managed
from runtime_agent.protocol import Availability


class Overview(BaseModel):
    accounts: int
    published_apps: int
    pending_submissions: int
    approved_packages: int | None
    managed_instances: int
    runtime: Availability | None
    runtime_reason: str | None


class Infrastructure(BaseModel):
    managed_instances: int
    runtime: Availability | None
    runtime_reason: str | None


def installation_count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(AppInstance).where(
        AppInstance.runtime_type == "managed_container", AppInstance.removed_at.is_(None),
    ))


def overview(db: Session, actor: User, access: managed.Access) -> Overview:
    packages = managed.install_options(db, actor, access)
    return Overview(
        accounts=db.scalar(select(func.count()).select_from(User)),
        published_apps=db.scalar(select(func.count()).select_from(Application).where(repo.is_published())),
        pending_submissions=db.scalar(select(func.count()).select_from(Application).where(
            Application.status == "pending_review", Application.visibility == "catalog",
        )),
        approved_packages=packages.approved_packages,
        managed_instances=installation_count(db),
        runtime=packages.availability,
        runtime_reason=packages.reason,
    )


def infrastructure(db: Session, access: managed.Access) -> Infrastructure:
    restriction = access.restriction
    status = None if restriction else managed.runtime_status(access)
    return Infrastructure(
        managed_instances=installation_count(db), runtime=status,
        runtime_reason=status.reason if status else restriction,
    )

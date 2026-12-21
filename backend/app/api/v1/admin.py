from fastapi import APIRouter, Depends, Request, Response
from pydantic import UUID4

from app import repositories as repo
from app.api.dependencies import Admin, DB, RuntimeAccess, require_admin
from app.import_schemas import ImportTarget
from app.schemas import (
    AccessInput, AccountView, AdminSettings, AppUpdate, CategoryInput, CategoryView, CreateAccountInput,
    FeatureInput, ManagedApp, ManagedCard, ModerationTransition, PasswordPolicy, RoleInput,
)
from app.services import accounts, categories, listings, operations, package_admin
from runtime_agent.protocol import PackageReview

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/account-policy")
def account_policy(request: Request) -> PasswordPolicy:
    return PasswordPolicy(minimum_length=request.app.state.settings.password_min_length)


@router.get("/settings")
def settings_view(request: Request) -> AdminSettings:
    settings = request.app.state.settings
    return AdminSettings(
        profile=settings.profile, registration_enabled=settings.registration_enabled, session_hours=settings.session_hours,
        lan_enabled=settings.lan_ip is not None, minimum_length=settings.password_min_length,
    )


@router.get("/overview")
def overview(db: DB, actor: Admin, access: RuntimeAccess) -> operations.Overview:
    return operations.overview(db, actor, access)


@router.get("/packages")
def packages(db: DB, actor: Admin, access: RuntimeAccess) -> package_admin.PackageConsole:
    return package_admin.console(db, actor, access)


@router.get("/packages/{package_id}")
def inspect_package(package_id: UUID4, access: RuntimeAccess) -> PackageReview:
    return package_admin.inspect(access, package_id)


@router.get("/packages/candidates/{candidate_id}")
def inspect_candidate(candidate_id: UUID4, db: DB, actor: Admin, access: RuntimeAccess) -> PackageReview:
    return package_admin.inspect_candidate(db, actor, access, candidate_id)


@router.post("/packages/candidates/{candidate_id}/approve")
def approve_candidate(candidate_id: UUID4, payload: package_admin.CandidateApprovalInput,
                      db: DB, actor: Admin, access: RuntimeAccess) -> PackageReview:
    return package_admin.approve(db, actor, access, candidate_id, payload)


@router.put("/packages/{package_id}/application")
def associate_package(package_id: UUID4, payload: package_admin.AssociationInput,
                      db: DB, actor: Admin, access: RuntimeAccess) -> ImportTarget:
    return package_admin.associate(db, actor, access, package_id, payload)


@router.get("/infrastructure")
def infrastructure(db: DB, access: RuntimeAccess) -> operations.Infrastructure:
    return operations.infrastructure(db, access)


@router.get("/accounts", response_model=list[AccountView])
def list_accounts(db: DB):
    return accounts.list_accounts(db)


@router.post("/accounts", status_code=201, response_model=AccountView)
def create_account(payload: CreateAccountInput, request: Request, db: DB):
    settings = request.app.state.settings
    accounts.require_unreserved_username(payload.username, settings.runtime_operator)
    return accounts.create_account(db, payload, payload.role, settings.password_min_length)


@router.patch("/accounts/{user_id}", response_model=AccountView)
def set_account_access(user_id: int, payload: AccessInput, db: DB):
    return accounts.change_account(db, user_id, payload)


@router.patch("/accounts/{user_id}/role", response_model=AccountView)
def set_account_role(user_id: int, payload: RoleInput, db: DB):
    return accounts.change_account(db, user_id, payload)


@router.get("/apps")
def list_apps(db: DB) -> list[ManagedCard]:
    return listings.list_managed(db, repo.moderation_apps())


@router.get("/apps/{app_id}")
def get_app(app_id: int, db: DB) -> ManagedApp:
    return listings.managed_detail(repo.require_listing(db, repo.moderation_apps(), app_id), include_inspection=False)


@router.put("/apps/{app_id}")
def edit_app(app_id: int, payload: AppUpdate, db: DB, access: RuntimeAccess) -> ManagedApp:
    return listings.update(db, repo.require_listing(db, repo.moderation_apps(), app_id), payload, moderation=True, access=access)


@router.post("/apps/{app_id}/transition")
def change_status(app_id: int, payload: ModerationTransition, db: DB, access: RuntimeAccess) -> ManagedApp:
    return listings.moderate(db, repo.require_listing(db, repo.moderation_apps(), app_id), payload, access)


@router.patch("/apps/{app_id}/featured")
def change_featured(app_id: int, payload: FeatureInput, db: DB) -> ManagedApp:
    return listings.feature(db, repo.require_listing(db, repo.moderation_apps(), app_id), payload)


@router.post("/categories", status_code=201, response_model=CategoryView)
def create_category(payload: CategoryInput, db: DB):
    return categories.save(db, payload)


@router.put("/categories/{category_id}", response_model=CategoryView)
def edit_category(category_id: int, payload: CategoryInput, db: DB):
    return categories.save(db, payload, category_id)


@router.delete("/categories/{category_id}", status_code=204)
def delete_category(category_id: int, db: DB) -> Response:
    categories.remove(db, category_id)
    return Response(status_code=204)

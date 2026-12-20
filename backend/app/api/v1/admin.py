from fastapi import APIRouter, Depends, Request, Response

from app.api.dependencies import DB, require_admin
from app.schemas import AccessInput, AccountInput, AccountView, CategoryInput, CategoryView, InviteAccountInput, PasswordPolicy
from app.services import accounts, categories

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/account-policy")
def account_policy(request: Request) -> PasswordPolicy:
    return PasswordPolicy(minimum_length=request.app.state.settings.password_min_length)


@router.get("/creators", response_model=list[AccountView])
def list_creators(db: DB):
    return accounts.invited_accounts(db, ("creator",))


@router.post("/creators", status_code=201, response_model=AccountView)
def invite_creator(payload: AccountInput, request: Request, db: DB):
    return accounts.invite(db, payload, minimum_length=request.app.state.settings.password_min_length)


@router.patch("/creators/{user_id}", response_model=AccountView)
def set_creator_access(user_id: int, payload: AccessInput, db: DB):
    return accounts.set_access(db, user_id, payload.is_active)


@router.get("/accounts", response_model=list[AccountView])
def list_accounts(db: DB):
    return accounts.invited_accounts(db, ("creator", "user"))


@router.post("/accounts", status_code=201, response_model=AccountView)
def invite_account(payload: InviteAccountInput, request: Request, db: DB):
    return accounts.invite(db, payload, payload.role, minimum_length=request.app.state.settings.password_min_length)


@router.patch("/accounts/{user_id}", response_model=AccountView)
def set_account_access(user_id: int, payload: AccessInput, db: DB):
    return accounts.set_access(db, user_id, payload.is_active, ("creator", "user"))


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

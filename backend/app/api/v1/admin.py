from fastapi import APIRouter, Depends, Response

from app.api.dependencies import DB, require_admin
from app.schemas import AccessInput, AccountInput, AccountView, CategoryInput, CategoryView
from app.services import accounts, categories

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/creators", response_model=list[AccountView])
def list_creators(db: DB):
    return accounts.creators(db)


@router.post("/creators", status_code=201, response_model=AccountView)
def invite_creator(payload: AccountInput, db: DB):
    return accounts.invite(db, payload)


@router.patch("/creators/{user_id}", response_model=AccountView)
def set_creator_access(user_id: int, payload: AccessInput, db: DB):
    return accounts.set_access(db, user_id, payload.is_active)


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

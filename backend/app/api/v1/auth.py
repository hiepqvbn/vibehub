from fastapi import APIRouter, Request, Response

from app.api.dependencies import Actor, CurrentUser, DB
from app import repositories as repo
from app.schemas import AccountPreferences, Login, SessionAccount
from app.services import accounts

router = APIRouter(prefix="/auth", tags=["authentication"])
COOKIE_PATH = "/api/v1"


@router.get("/me", response_model=SessionAccount | None)
def current_account(user: CurrentUser):
    return user


@router.patch("/me", response_model=SessionAccount)
def set_preferences(payload: AccountPreferences, db: DB, actor: Actor):
    actor.start_in_my_apps = payload.start_in_my_apps
    repo.commit(db)
    return actor


@router.post("/login", response_model=SessionAccount)
def login(payload: Login, request: Request, response: Response, db: DB):
    settings = request.app.state.settings
    limit = request.app.state.login_limit
    limit.reserve_attempt()
    user, token = accounts.login(db, payload, settings.session_hours, request.cookies.get(settings.cookie_name))
    limit.reset()
    response.set_cookie(
        settings.cookie_name, token, max_age=settings.session_hours * 3600,
        path=COOKIE_PATH, httponly=True, samesite="strict", secure=request.url.scheme == "https",
    )
    return user


@router.post("/logout", status_code=204)
def logout(request: Request, db: DB) -> Response:
    name = request.app.state.settings.cookie_name
    accounts.revoke_session(db, request.cookies.get(name))
    db.commit()
    response = Response(status_code=204)
    response.delete_cookie(name, path=COOKIE_PATH, httponly=True, samesite="strict")
    return response

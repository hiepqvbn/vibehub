from fastapi import APIRouter, Request, Response

from app.api.dependencies import Actor, CurrentUser, DB
from app import repositories as repo
from app.core.config import Settings
from app.core.errors import Problem
from app.schemas import AccountPreferences, Login, RegisterInput, RegistrationPolicy, SessionAccount
from app.services import accounts

router = APIRouter(prefix="/auth", tags=["authentication"])
COOKIE_PATH = "/api/v1"


def set_session_cookie(settings: Settings, request: Request, response: Response, token: str) -> None:
    response.set_cookie(
        settings.cookie_name, token, max_age=settings.session_hours * 3600,
        path=COOKIE_PATH, httponly=True, samesite="strict", secure=request.url.scheme == "https",
    )


@router.get("/registration")
def registration_policy(request: Request) -> RegistrationPolicy:
    settings = request.app.state.settings
    return RegistrationPolicy(enabled=settings.registration_enabled, minimum_length=settings.password_min_length)


@router.post("/register", status_code=201, response_model=SessionAccount)
def register(payload: RegisterInput, request: Request, response: Response, db: DB, actor: CurrentUser):
    settings = request.app.state.settings
    if not settings.registration_enabled:
        raise Problem(403, "Sign-up is disabled for this catalog.")
    if actor is not None:
        raise Problem(409, "Sign out before creating another account.")
    request.app.state.registration_limit.reserve_attempt()
    accounts.require_unreserved_username(payload.username, settings.runtime_operator)
    user = accounts.stage_account(db, payload, "user", settings.password_min_length)
    token = accounts.stage_session(db, user, settings.session_hours, request.cookies.get(settings.cookie_name))
    repo.commit(db, "That username is already taken.")
    set_session_cookie(settings, request, response, token)
    return user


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
    set_session_cookie(settings, request, response, token)
    return user


@router.post("/logout", status_code=204)
def logout(request: Request, db: DB) -> Response:
    name = request.app.state.settings.cookie_name
    accounts.revoke_session(db, request.cookies.get(name))
    db.commit()
    response = Response(status_code=204)
    response.delete_cookie(name, path=COOKIE_PATH, httponly=True, samesite="strict")
    return response

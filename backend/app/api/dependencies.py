from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.errors import Problem
from app.models import User
from app.services.accounts import authenticated_user
from app.services.managed import Access


def database(request: Request) -> Iterator[Session]:
    with request.app.state.sessions() as db:
        yield db


DB = Annotated[Session, Depends(database)]


def session_user(request: Request, db: DB) -> User | None:
    token = request.cookies.get(request.app.state.settings.cookie_name)
    return authenticated_user(db, token)


CurrentUser = Annotated[User | None, Depends(session_user)]


def require_actor(user: CurrentUser) -> User:
    if user is None:
        raise Problem(401, "Sign in to continue.")
    return user


Actor = Annotated[User, Depends(require_actor)]


def require_admin(user: Actor) -> User:
    if user.role != "admin":
        raise Problem(403, "Administrator access is required.")
    return user


Admin = Annotated[User, Depends(require_admin)]


def local_access(request: Request, actor: Actor) -> Access:
    return access_for(request, actor)


def access_for(request: Request, actor: User | None) -> Access:
    return Access(
        request.app.state.settings, actor.username if actor else "", request.url.hostname or "",
        request.client.host if request.client else "",
    )


RuntimeAccess = Annotated[Access, Depends(local_access)]

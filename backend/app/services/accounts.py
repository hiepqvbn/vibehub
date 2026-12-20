from collections import deque
from datetime import timedelta
from hashlib import sha256
from secrets import token_urlsafe
from threading import Lock
from time import monotonic

from pwdlib import PasswordHash
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import repositories as repo
from app.core.errors import Problem
from app.db.database import utc_now
from app.models import LoginSession, User
from app.schemas import AccountInput, InvitedRole, Login, Role

passwords = PasswordHash.recommended()
DUMMY_HASH = passwords.hash(token_urlsafe(32))


class LoginLimit:
    """Bound password verification attempts in the loopback server."""

    def __init__(self):
        self.attempts: deque[float] = deque()
        self.lock = Lock()

    def reserve_attempt(self) -> None:
        with self.lock:
            now = monotonic()
            while self.attempts and now - self.attempts[0] >= 60:
                self.attempts.popleft()
            if len(self.attempts) >= 8:
                raise Problem(429, "Too many sign-in attempts. Try again in a minute.")
            self.attempts.append(now)

    def reset(self) -> None:
        with self.lock:
            self.attempts.clear()


def check_new_password(password: str, minimum_length: int) -> None:
    if len(password) < minimum_length:
        label = "character" if minimum_length == 1 else "characters"
        raise Problem(422, f"Use at least {minimum_length} {label} for the password.")
    if len(password) > 128:
        raise Problem(422, "Use at most 128 characters for the password.")


def stage_account(db: Session, payload: AccountInput, role: Role, minimum_length: int = 12) -> User:
    check_new_password(payload.password, minimum_length)
    if repo.user_by_name(db, payload.username) is not None:
        raise Problem(409, "That username is already taken.")
    user = User(
        username=payload.username, display_name=payload.display_name,
        role=role, password_hash=passwords.hash(payload.password),
    )
    db.add(user)
    return user


def invited_accounts(db: Session, roles: tuple[InvitedRole, ...]) -> list[User]:
    return list(db.scalars(select(User).where(User.role.in_(roles)).order_by(User.username)))


def invite(db: Session, payload: AccountInput, role: InvitedRole = "creator", *, minimum_length: int = 12) -> User:
    user = stage_account(db, payload, role, minimum_length)
    repo.commit(db, "That username is already taken.")
    return user


def reset_password(db: Session, username: str, password: str, minimum_length: int) -> None:
    check_new_password(password, minimum_length)
    user = repo.user_by_name(db, username)
    if user is None:
        raise Problem(404, "Account not found.")
    user.password_hash = passwords.hash(password)
    db.execute(delete(LoginSession).where(LoginSession.user_id == user.id))
    repo.commit(db)


def set_access(db: Session, user_id: int, active: bool, roles: tuple[InvitedRole, ...] = ("creator",)) -> User:
    user = db.get(User, user_id)
    if user is None or user.role not in roles:
        raise Problem(404, "Account not found.")
    user.is_active = active
    if not active:
        db.execute(delete(LoginSession).where(LoginSession.user_id == user.id))
    repo.commit(db)
    return user


def token_digest(token: str) -> str:
    return sha256(token.encode("utf-8")).hexdigest()


def revoke_session(db: Session, token: str | None) -> None:
    if token and len(token) == 43:
        db.execute(delete(LoginSession).where(LoginSession.token_digest == token_digest(token)))


def authenticated_user(db: Session, token: str | None) -> User | None:
    if not token or len(token) != 43:
        return None
    login = db.get(LoginSession, token_digest(token))
    if login is None or login.expires_at <= utc_now() or not login.user.is_active:
        return None
    return login.user


def login(db: Session, payload: Login, session_hours: int, previous_token: str | None) -> tuple[User, str]:
    user = repo.user_by_name(db, payload.username)
    verified, replacement = passwords.verify_and_update(
        payload.password, user.password_hash if user is not None else DUMMY_HASH,
    )
    if user is None or not verified or not user.is_active:
        raise Problem(401, "Username or password is incorrect.")
    if replacement:
        user.password_hash = replacement
    now = utc_now()
    db.execute(delete(LoginSession).where(LoginSession.expires_at <= now))
    revoke_session(db, previous_token)
    token = token_urlsafe(32)
    db.add(LoginSession(
        token_digest=token_digest(token), user=user, expires_at=now + timedelta(hours=session_hours),
    ))
    repo.commit(db)
    return user, token

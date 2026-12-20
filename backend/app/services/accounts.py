from collections import deque
from datetime import timedelta
from hashlib import sha256
from secrets import token_urlsafe
from threading import Lock
from time import monotonic

from pwdlib import PasswordHash
from sqlalchemy import delete, or_, select, update
from sqlalchemy.orm import Session, aliased

from app import repositories as repo
from app.core.errors import Problem
from app.db.database import utc_now
from app.models import LoginSession, User
from app.schemas import AccessInput, AccountInput, Login, Role, RoleInput

passwords = PasswordHash.recommended()
DUMMY_HASH = passwords.hash(token_urlsafe(32))


class AttemptLimit:
    """Bound expensive password operations across the local process."""

    def __init__(self, maximum: int, message: str):
        self.maximum = maximum
        self.message = message
        self.attempts: deque[float] = deque()
        self.lock = Lock()

    def reserve_attempt(self) -> None:
        with self.lock:
            now = monotonic()
            while self.attempts and now - self.attempts[0] >= 60:
                self.attempts.popleft()
            if len(self.attempts) >= self.maximum:
                raise Problem(429, self.message)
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


def list_accounts(db: Session) -> list[User]:
    return list(db.scalars(select(User).order_by(User.username)))


def require_unreserved_username(username: str, runtime_operator: str) -> None:
    if username == runtime_operator:
        raise Problem(409, "That username is reserved for local setup in the terminal.")


def create_account(db: Session, payload: AccountInput, role: Role, minimum_length: int) -> User:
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


def change_account(db: Session, user_id: int, change: AccessInput | RoleInput) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise Problem(404, "Account not found.")
    values = change.model_dump()
    statement = update(User).where(User.id == user.id)
    disabling = values.get("is_active") is False
    if disabling or values.get("role") == "user":
        # Keep the check and write together so simultaneous changes cannot remove both admins.
        other = aliased(User)
        active_admin = select(other.id).where(
            other.id != user.id, other.role == "admin", other.is_active.is_(True),
        ).exists()
        statement = statement.where(or_(User.role != "admin", User.is_active.is_(False), active_admin))
    result = db.execute(statement.values(**values), execution_options={"synchronize_session": False})
    if result.rowcount != 1:
        raise Problem(409, "Keep at least one active administrator.")
    if disabling:
        db.execute(delete(LoginSession).where(LoginSession.user_id == user.id))
    db.refresh(user)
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
    token = stage_session(db, user, session_hours, previous_token)
    repo.commit(db)
    return user, token


def stage_session(db: Session, user: User, session_hours: int, previous_token: str | None = None) -> str:
    now = utc_now()
    with db.no_autoflush:
        db.execute(delete(LoginSession).where(LoginSession.expires_at <= now))
        revoke_session(db, previous_token)
    token = token_urlsafe(32)
    db.add(LoginSession(
        token_digest=token_digest(token), user=user, expires_at=now + timedelta(hours=session_hours),
    ))
    return token

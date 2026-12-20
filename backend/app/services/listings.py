from sqlalchemy import Select
from sqlalchemy.orm import Session

from app import repositories as repo
from app.core.errors import Problem
from app.db.database import utc_now
from app.models import Application, User
from app.schemas import AppInput, AppUpdate, FeatureInput, ManagedApp, ManagedCard, ModerationTransition, Transition
from app.services.catalog import card_fields, detail_fields, methods_for


def managed_detail(app: Application) -> ManagedApp:
    return ManagedApp(
        **detail_fields(app), id=app.id, status=app.status, visibility=app.visibility, revision=app.revision,
        keywords=app.keywords, review_note=app.review_note,
    )


def list_managed(db: Session, scope: Select[tuple[Application]]) -> list[ManagedCard]:
    apps = db.scalars(scope.order_by(Application.updated_at.desc(), Application.id.desc()))
    return [ManagedCard(**card_fields(app), id=app.id, status=app.status, visibility=app.visibility) for app in apps]


def create(db: Session, actor: User, payload: AppInput) -> ManagedApp:
    category = repo.require_category(db, payload.category_id) if payload.category_id is not None else None
    app = Application(
        **payload.model_dump(mode="json"),
        slug=repo.unique_slug(db, Application, payload.name, "app"),
        status="draft",
        category=category,
        creator=actor,
    )
    db.add(app)
    repo.commit(db, "This listing could not be saved. Reload and try again.")
    return managed_detail(app)


def check_revision(app: Application, revision: int) -> None:
    if app.revision != revision:
        raise Problem(409, "This listing changed. Reload it and try again.")


def check_ready(app: Application) -> None:
    required = {
        "short description": app.short_description,
        "category": app.category_id,
        "overview": app.description,
        "problem it solves": app.problem_statement,
        "privacy information": app.privacy_information,
        "license": app.license,
        "version": app.version,
        "supported platforms": app.platforms,
        "a live link, GitHub release, or self-hosting setup with a GitHub repository": methods_for(app),
    }
    missing = [label for label, value in required.items() if not value]
    if missing:
        raise Problem(422, "Complete the following before review or publication. " + ", ".join(missing) + ".")


def update(db: Session, app: Application, payload: AppUpdate, *, moderation: bool = False) -> ManagedApp:
    check_revision(app, payload.revision)
    if app.status == "archived":
        raise Problem(409, "Restore this listing to draft before editing it.")
    if moderation and app.status != "published":
        raise Problem(409, "Review the submitted listing or ask its owner for changes.")
    if not moderation and app.status == "pending_review":
        raise Problem(409, "Withdraw the submission before editing.")
    category = repo.require_category(db, payload.category_id) if payload.category_id is not None else None
    for key, value in payload.model_dump(mode="json", exclude={"revision"}).items():
        setattr(app, key, value)
    app.category = category
    if moderation:
        check_ready(app)
    else:
        app.status = "draft"
        app.visibility = "private"
        app.is_featured = False
        app.review_note = ""
    app.updated_at = utc_now()
    repo.commit(db, "This listing could not be saved. Reload and try again.")
    return managed_detail(app)


def transition(db: Session, app: Application, payload: Transition) -> ManagedApp:
    moves = {
        "submit": ({"draft", "rejected"}, "pending_review", "catalog"),
        "withdraw": ({"pending_review"}, "draft", "private"),
        "archive": ({"draft", "pending_review", "published", "rejected"}, "archived", "private"),
        "restore": ({"archived"}, "draft", "private"),
    }
    check_revision(app, payload.revision)
    sources, status, visibility = moves[payload.action]
    if app.status not in sources:
        raise Problem(409, "This action is unavailable for the current listing status.")
    if payload.action == "submit":
        check_ready(app)
    app.status = status
    app.visibility = visibility
    app.review_note = ""
    app.is_featured = False
    repo.commit(db)
    return managed_detail(app)


def moderate(db: Session, app: Application, payload: ModerationTransition) -> ManagedApp:
    moves = {
        "publish": ({"pending_review"}, "published"),
        "reject": ({"pending_review"}, "rejected"),
        "archive": ({"pending_review", "published", "rejected"}, "archived"),
    }
    check_revision(app, payload.revision)
    sources, status = moves[payload.action]
    if app.status not in sources:
        raise Problem(409, "This action is unavailable for the current listing status.")
    if payload.action == "publish":
        check_ready(app)
        if app.published_at is None:
            app.published_at = utc_now()
    if payload.action == "reject" and not payload.note:
        raise Problem(422, "Add feedback so the owner knows what to change.")
    app.status = status
    app.review_note = payload.note if payload.action == "reject" else ""
    if status != "published":
        app.is_featured = False
    repo.commit(db)
    return managed_detail(app)


def feature(db: Session, app: Application, payload: FeatureInput) -> ManagedApp:
    check_revision(app, payload.revision)
    if app.status != "published":
        raise Problem(409, "Publish the listing before featuring it.")
    app.is_featured = payload.is_featured
    repo.commit(db)
    return managed_detail(app)

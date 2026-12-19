from sqlalchemy.orm import Session

from app import repositories as repo
from app.core.errors import Problem
from app.db.database import utc_now
from app.models import Application, User
from app.schemas import AppInput, AppUpdate, FeatureInput, ManagedApp, ManagedCard, Transition
from app.services.catalog import card_fields, detail_fields, methods_for


def managed_detail(app: Application) -> ManagedApp:
    return ManagedApp(
        **detail_fields(app), id=app.id, status=app.status, revision=app.revision,
        keywords=app.keywords, review_note=app.review_note,
    )


def list_managed(db: Session, actor: User) -> list[ManagedCard]:
    apps = db.scalars(repo.managed_apps(actor).order_by(Application.updated_at.desc(), Application.id.desc()))
    return [ManagedCard(**card_fields(app), id=app.id, status=app.status) for app in apps]


def create(db: Session, actor: User, payload: AppInput) -> ManagedApp:
    category = repo.require_category(db, payload.category_id)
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


def update(db: Session, actor: User, app: Application, payload: AppUpdate) -> ManagedApp:
    check_revision(app, payload.revision)
    if app.status == "archived":
        raise Problem(409, "Restore this listing to draft before editing it.")
    category = repo.require_category(db, payload.category_id)
    for key, value in payload.model_dump(mode="json", exclude={"revision"}).items():
        setattr(app, key, value)
    app.category = category
    if app.status == "published" and actor.role == "admin":
        check_ready(app)
    else:
        app.status = "draft"
        app.is_featured = False
        app.review_note = ""
    app.updated_at = utc_now()
    repo.commit(db, "This listing could not be saved. Reload and try again.")
    return managed_detail(app)


def transition(db: Session, actor: User, app: Application, payload: Transition) -> ManagedApp:
    check_revision(app, payload.revision)
    action = payload.action
    if action in {"publish", "reject"} and actor.role != "admin":
        raise Problem(403, "Administrator access is required.")

    allowed_sources = {
        "submit": {"draft", "rejected"},
        "publish": {"draft", "pending_review", "rejected"},
        "reject": {"pending_review"},
        "archive": {"draft", "pending_review", "published", "rejected"},
        "restore": {"archived"},
    }
    if app.status not in allowed_sources[action]:
        raise Problem(409, "This action is unavailable for the current listing status.")
    if action in {"submit", "publish"}:
        check_ready(app)
    targets = {
        "submit": "pending_review", "publish": "published", "reject": "rejected",
        "archive": "archived", "restore": "draft",
    }
    app.status = targets[action]
    app.review_note = payload.note if action == "reject" else ""
    if action == "publish" and app.published_at is None:
        app.published_at = utc_now()
    if app.status != "published":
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

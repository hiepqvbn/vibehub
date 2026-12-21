from sqlalchemy import Select, select, text
from sqlalchemy.orm import Session, selectinload

from app import repositories as repo
from app.core.errors import Problem
from app.db.database import utc_now
from app.models import Application, User
from app.package_schemas import HostingStatus
from app.schemas import AppCreate, AppUpdate, FeatureInput, ManagedApp, ManagedCard, ModerationTransition, Transition
from app.services import managed, package_links, studio_imports, studio_releases
from app.services.catalog import card_fields, detail_fields, methods_for


def managed_detail(app: Application, *, include_inspection: bool = True) -> ManagedApp:
    return ManagedApp(
        **detail_fields(app, has_package=bool(app.approved_packages)),
        id=app.id, status=app.status, visibility=app.visibility, revision=app.revision,
        keywords=app.keywords, review_note=app.review_note,
        package_release=studio_releases.release_view(app.package_release) if app.package_release else None,
        source_repository=app.source if include_inspection else None,
        compatibility_report=app.compatibility_report if include_inspection else None,
    )


def hosting_status(app: Application, approved: bool, available: bool, eligible: bool) -> HostingStatus:
    if available:
        return "installable"
    release = app.package_release
    if approved or (release and release.approved_package_id):
        return "unavailable" if eligible else "approved"
    if release:
        return "awaiting_approval" if release.staged_image else "package_review"
    report = (app.compatibility_report or {}).get("status")
    if report == "ready_for_review":
        return "package_review"
    if report == "needs_attention":
        return "issues"
    if report == "missing":
        return "manifest_missing"
    if report == "unavailable":
        return "check_unavailable"
    return "source_only" if app.links.get("repository") else "unchecked"


def list_managed(db: Session, scope: Select[tuple[Application]], access: managed.Access | None = None) -> list[ManagedCard]:
    linked, available = managed.catalog_packages(db, access)
    associated = package_links.associated_applications(db) | linked
    eligible = access is not None and access.restriction is None
    apps = db.scalars(scope.options(selectinload(Application.package_release))
                     .order_by(Application.updated_at.desc(), Application.id.desc()))
    return [ManagedCard(
        **card_fields(app, has_package=app.id in associated), id=app.id, status=app.status, visibility=app.visibility,
        package_status=app.package_release.status if app.package_release else "untracked",
        hosting_status=hosting_status(app, app.id in associated, app.id in available, eligible),
    ) for app in apps]


def create(db: Session, actor: User, payload: AppCreate, preview: studio_imports.Preview | None = None) -> ManagedApp:
    if preview and payload.source:
        raise Problem(422, "Choose one source for the import.")
    if preview and preview.result.repository and not payload.separate_import:
        # Serialize the owner check and save, including imports that choose different display names.
        if db.get_bind().dialect.name == "sqlite":
            db.execute(text("BEGIN IMMEDIATE"))
        else:
            db.execute(select(User.id).where(User.id == actor.id).with_for_update())
        if studio_imports.targets(db, actor, preview.result)[0]:
            raise Problem(409, "This repository already has a Studio listing. Choose Update or Import as separate application.")
    category = repo.require_category(db, payload.category_id) if payload.category_id is not None else None
    app = Application(
        **payload.model_dump(mode="json", exclude={"source", "preview_id", "separate_import"}),
        slug=repo.unique_slug(db, Application, payload.name, "app"),
        status="draft",
        category=category,
        creator=actor,
        package_release=studio_releases.prepare(payload.source) if payload.source else None,
    )
    if preview:
        studio_imports.save_report(app, preview.result)
        app.package_release = studio_imports.tracked_release(preview)
    db.add(app)
    repo.commit(db, "This listing could not be saved. Reload and try again.")
    return managed_detail(app)


def check_revision(app: Application, revision: int) -> None:
    if app.revision != revision:
        raise Problem(409, "This listing changed. Reload it and try again.")


def check_ready(db: Session, app: Application, access: managed.Access | None) -> None:
    distribution = methods_for(app)
    if not distribution:
        _, available = managed.catalog_packages(db, access)
        if app.id in available and app.id in package_links.associated_applications(db):
            distribution = ["managed"]
    required = {
        "short description": app.short_description,
        "category": app.category_id,
        "overview": app.description,
        "problem it solves": app.problem_statement,
        "privacy information": app.privacy_information,
        "license": app.license,
        "version": app.version,
        "supported platforms": app.platforms,
        "a distribution option (GitHub source, download, website, self-hosting, or an available managed package)": distribution,
    }
    missing = [label for label, value in required.items() if not value]
    if missing:
        raise Problem(422, "Complete the following before review or publication. " + ", ".join(missing) + ".")


def update(db: Session, app: Application, payload: AppUpdate, *, moderation: bool = False,
           access: managed.Access | None = None) -> ManagedApp:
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
        check_ready(db, app, access)
    else:
        app.status = "draft"
        app.visibility = "private"
        app.is_featured = False
        app.review_note = ""
    app.updated_at = utc_now()
    repo.commit(db, "This listing could not be saved. Reload and try again.")
    return managed_detail(app, include_inspection=not moderation)


def transition(db: Session, app: Application, payload: Transition, access: managed.Access) -> ManagedApp:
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
        check_ready(db, app, access)
    app.status = status
    app.visibility = visibility
    app.review_note = ""
    app.is_featured = False
    repo.commit(db)
    return managed_detail(app)


def moderate(db: Session, app: Application, payload: ModerationTransition, access: managed.Access) -> ManagedApp:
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
        check_ready(db, app, access)
        if app.published_at is None:
            app.published_at = utc_now()
    if payload.action == "reject" and not payload.note:
        raise Problem(422, "Add feedback so the owner knows what to change.")
    app.status = status
    app.review_note = payload.note if payload.action == "reject" else ""
    if status != "published":
        app.is_featured = False
    repo.commit(db)
    return managed_detail(app, include_inspection=False)


def feature(db: Session, app: Application, payload: FeatureInput) -> ManagedApp:
    check_revision(app, payload.revision)
    if app.status != "published":
        raise Problem(409, "Publish the listing before featuring it.")
    app.is_featured = payload.is_featured
    repo.commit(db)
    return managed_detail(app, include_inspection=False)

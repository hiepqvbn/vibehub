from sqlalchemy import select
from sqlalchemy.orm import Session

from app import repositories as repo
from app.core.errors import Problem
from app.core.text import folded, words
from app.models import Application, Category
from app.schemas import AppCard, AppDetail, AppPage, AppQuery, CatalogView, CategoryView, Method

STOP_WORDS = {"a", "an", "and", "for", "i", "my", "our", "the", "to", "with", "your"}


def methods_for(app: Application) -> list[Method]:
    methods: list[Method] = []
    if app.links.get("live"):
        methods.append("browser")
    if app.links.get("download"):
        methods.append("download")
    if app.links.get("repository") and (app.installation_guide or app.links.get("self_host")):
        methods.append("self_host")
    return methods


def card_fields(app: Application) -> dict:
    return {
        "slug": app.slug,
        "name": app.name,
        "short_description": app.short_description,
        "creator": app.creator.display_name,
        "category": app.category,
        "icon_url": app.icon_url,
        "tags": app.tags,
        "platforms": app.platforms,
        "methods": methods_for(app),
        "is_featured": app.is_featured,
        "published_at": app.published_at,
        "updated_at": app.updated_at,
    }


def detail_fields(app: Application) -> dict:
    return {
        **card_fields(app),
        "description": app.description,
        "problem_statement": app.problem_statement,
        "features": app.features,
        "screenshots": app.screenshots,
        "links": app.links,
        "version": app.version,
        "license": app.license,
        "privacy_information": app.privacy_information,
        "installation_guide": app.installation_guide,
    }


def metadata(db: Session, demo: bool) -> CatalogView:
    tags: dict[str, str] = {}
    for app_tags in db.scalars(
        select(Application.tags).where(Application.status == "published").order_by(Application.id),
    ):
        for tag in app_tags:
            tags.setdefault(folded(tag), tag)
    return CatalogView(
        categories=[CategoryView.model_validate(category) for category in repo.category_list(db)],
        tags=sorted(tags.values(), key=folded),
        demo=demo,
    )


def matches_text(app: Application, terms: set[str]) -> bool:
    if not terms:
        return True
    text = " ".join(words(" ".join([
        app.name, app.short_description, app.description, app.problem_statement,
        app.category.name, app.category.description, *app.tags, *app.keywords,
    ])))
    return all(term in text for term in terms)


def explore(db: Session, query: AppQuery) -> AppPage:
    statement = repo.published_apps().order_by(Application.published_at.desc(), Application.id.desc())
    if query.category:
        statement = statement.where(Application.category.has(Category.slug == query.category))
    if query.featured is not None:
        statement = statement.where(Application.is_featured == query.featured)
    if query.slugs:
        statement = statement.where(Application.slug.in_(query.slugs))

    terms = set(words(query.q)) - STOP_WORDS
    tag = folded(query.tag)
    matches = [
        app for app in db.scalars(statement)
        if (not query.platform or query.platform in app.platforms)
        and (not query.method or query.method in methods_for(app))
        and (not tag or any(folded(item) == tag for item in app.tags))
        and matches_text(app, terms)
    ]
    if query.sort == "name":
        matches.sort(key=lambda app: (folded(app.name), app.slug))
    offset = (query.page - 1) * query.size
    return AppPage(
        items=[AppCard(**card_fields(app)) for app in matches[offset:offset + query.size]],
        total=len(matches),
        page=query.page,
        size=query.size,
    )


def public_detail(db: Session, slug: str) -> AppDetail:
    app = db.scalar(repo.published_apps().where(Application.slug == slug))
    if app is None:
        raise Problem(404, "Application not found.")
    related = db.scalars(repo.published_apps().where(
        Application.category_id == app.category_id, Application.id != app.id,
    ).order_by(Application.published_at.desc(), Application.id.desc()).limit(3))
    return AppDetail(**detail_fields(app), related=[AppCard(**card_fields(item)) for item in related])

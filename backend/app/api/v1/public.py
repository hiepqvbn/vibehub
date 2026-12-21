from typing import Annotated

from fastapi import APIRouter, Query, Request

from app.api.dependencies import CurrentUser, DB, access_for
from app.schemas import AppDetail, AppPage, AppQuery, CatalogView, Slug
from app.services import catalog

router = APIRouter(tags=["catalog"])


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/catalog")
def metadata(request: Request, db: DB, actor: CurrentUser) -> CatalogView:
    return catalog.metadata(db, demo=request.app.state.settings.profile == "demo", access=access_for(request, actor))


@router.get("/apps")
def explore(query: Annotated[AppQuery, Query()], request: Request, db: DB, actor: CurrentUser) -> AppPage:
    return catalog.explore(db, query, access_for(request, actor))


@router.get("/apps/{slug}")
def detail(slug: Slug, db: DB) -> AppDetail:
    return catalog.public_detail(db, slug)

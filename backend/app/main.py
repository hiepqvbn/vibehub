from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.v1 import admin, auth, instances, manage, public, saved, studio_imports
from app.core.config import Settings
from app.core.errors import Problem
from app.core.limits import AttemptLimit
from app.db.database import engine_for, session_factory
from app.services.studio_imports import PreviewStore

API_PREFIX = "/api/v1"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    engine = engine_for(settings)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(
        title="VibeHub", version="0.4a.3", lifespan=lifespan,
        docs_url=None, redoc_url=None, openapi_url=f"{API_PREFIX}/openapi.json",
    )
    app.state.settings = settings
    app.state.sessions = session_factory(engine)
    app.state.login_limit = AttemptLimit(8, "Too many sign-in attempts. Try again in a minute.")
    app.state.registration_limit = AttemptLimit(5, "Too many sign-up attempts. Try again in a minute.")
    app.state.github_import_limit = AttemptLimit(6, "Too many GitHub imports. Try again in a minute.")
    app.state.import_previews = PreviewStore()
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.allowed_hosts)

    @app.exception_handler(Problem)
    async def handle_problem(_request: Request, error: Problem):
        return JSONResponse({"detail": error.detail}, status_code=error.status)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(_request: Request, error: RequestValidationError):
        details = [
            {key: issue[key] for key in ("loc", "msg", "type")}
            for issue in error.errors()
        ]
        return JSONResponse({"detail": details}, status_code=422)

    @app.middleware("http")
    async def protect_requests(request: Request, call_next):
        if request.method not in SAFE_METHODS:
            origin = request.headers.get("origin")
            if (
                request.headers.get("x-vibehub-request") != "1"
                or (origin is not None and origin not in settings.allowed_origins)
                or request.headers.get("sec-fetch-site") in {"cross-site", "same-site"}
            ):
                return JSONResponse({"detail": "This request must come from VibeHub."}, status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    for router in (public.router, auth.router, manage.router, studio_imports.router, admin.router, instances.router, saved.router):
        app.include_router(router, prefix=API_PREFIX)
    return app

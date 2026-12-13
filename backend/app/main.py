from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import Engine, create_engine
from sqlalchemy.exc import SQLAlchemyError

from app import accounts, bookings, email_auth, google_login, workshops
from app.config import Settings
from app.errors import Problem


def error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        {"code": code, "message": message},
        status_code=status,
        headers={"Cache-Control": "no-store"},
    )


def create_app(settings: Settings | None = None, engine: Engine | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            yield
        finally:
            if engine is None:
                app.state.engine.dispose()

    app = FastAPI(title="SlotSync", version="1.0.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = engine or create_engine(
        settings.database_url, pool_pre_ping=True, hide_parameters=True
    )

    @app.middleware("http")
    async def protect(request: Request, call_next):
        if (
            request.method in {"POST", "DELETE", "PUT", "PATCH"}
            and request.headers.get("origin") != settings.app_origin
        ):
            return error(403, "origin_denied", "Use the SlotSync site to make changes.")
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(Problem)
    async def handle(request: Request, exc: Problem):
        return error(exc.status, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError):
        return error(422, "invalid_input", "Check the supplied fields.")

    @app.exception_handler(SQLAlchemyError)
    async def unavailable(request: Request, exc: SQLAlchemyError):
        return error(503, "temporarily_unavailable", "Check your saved bookings and try again.")

    for router in (
        accounts.router,
        email_auth.router,
        google_login.router,
        workshops.router,
        bookings.router,
    ):
        app.include_router(router, prefix="/api/v1")
    return app

import fastapi
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from taskflow.api import auth, tasks, users
from taskflow.config import get_settings
from taskflow.db import lifespan
from taskflow.errors import DomainError
from taskflow.middleware import request_id_and_log


def create_app() -> FastAPI:
    app = FastAPI(
        lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None
    )

    @app.exception_handler(DomainError)
    async def domain_error_handler(_: Request, exc: DomainError) -> fastapi.responses.JSONResponse:
        return fastapi.responses.JSONResponse(
            status_code=exc.status_code, content={"detail": str(exc)}, headers=exc.headers
        )

    app.include_router(users.router, tags=["users"])
    app.include_router(tasks.router, tags=["tasks"])
    app.include_router(auth.router, tags=["auth"])

    settings = get_settings()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    app.middleware("http")(request_id_and_log)

    return app

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.health import router as health_router
from app.core.config import get_settings
from app.core.database import close_database, configure_database
from app.core.exceptions import (
    AppError,
    app_error_handler,
    http_error_handler,
    unexpected_error_handler,
)
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware
from app.core.redis import close_redis, get_redis
from app.modules.auth.router import router as auth_router
from app.modules.users.router import router as users_router
from app.modules.settings.router import router as settings_router
from app.modules.realtime.router import router as realtime_router
from app.modules.mt5.presentation.router import router as mt5_router
from app.modules.technical_analysis.presentation.router import router as technical_analysis_router
from app.modules.technical_analysis.presentation.analysis_api import router as analysis_router
from app.modules.strategies.router import strategy_router, setup_router
from app.modules.risk_management.router import router as risk_calculator_router

settings = get_settings()
logger = configure_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_database()
    get_redis()
    app.logger = logger
    logger.info("application.startup")
    yield
    await close_redis()
    await close_database()
    logger.info("application.shutdown")


def create_app() -> FastAPI:
    application = FastAPI(
        title=settings.app_name,
        version="0.2.0",
        debug=settings.app_debug,
        lifespan=lifespan,
        docs_url=f"{settings.api_v1_prefix}/docs",
        openapi_url=f"{settings.api_v1_prefix}/openapi.json",
        max_body_size=1_048_576,
    )
    application.logger = logger
    application.add_middleware(RequestContextMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-CSRF-Token", "X-Request-ID"],
    )
    application.add_exception_handler(AppError, app_error_handler)
    application.add_exception_handler(HTTPException, http_error_handler)
    application.add_exception_handler(Exception, unexpected_error_handler)

    @application.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        details = [
            {"field": ".".join(str(part) for part in error["loc"]), "message": error["msg"]}
            for error in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Request validation failed.",
                    "details": details,
                    "request_id": getattr(request.state, "request_id", None),
                }
            },
        )

    application.include_router(health_router, prefix=settings.api_v1_prefix)
    application.include_router(auth_router, prefix=settings.api_v1_prefix)
    application.include_router(users_router, prefix=settings.api_v1_prefix)
    application.include_router(settings_router, prefix=settings.api_v1_prefix)
    application.include_router(mt5_router, prefix=settings.api_v1_prefix)
    application.include_router(technical_analysis_router, prefix=settings.api_v1_prefix)
    application.include_router(analysis_router, prefix=settings.api_v1_prefix)
    application.include_router(strategy_router, prefix=settings.api_v1_prefix)
    application.include_router(setup_router, prefix=settings.api_v1_prefix)
    application.include_router(risk_calculator_router, prefix=settings.api_v1_prefix)
    application.include_router(realtime_router)
    return application


app = create_app()

"""
inference-api 엔트리포인트.

- FastAPI 앱 빌더 + lifespan (모델 로드/언로드)
- 로컬 실행: `python -m app.main` 또는 `uvicorn app.main:app --reload`
"""

from __future__ import annotations

from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logger import configure_logging
from app.core.middleware import ApiKeyAuthMiddleware, RequestContextMiddleware
from app.ml.loader import load_model_bundle
from app.routers import classify, embed, health


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ANN201
    settings = get_settings()
    logger = configure_logging()
    app.state.logger = logger

    logger.info(
        "loading_model",
        path=settings.MODEL_PATH,
        device_pref=settings.MODEL_DEVICE,
    )
    try:
        bundle = load_model_bundle(settings)
    except Exception as exc:
        logger.error("model_load_failed", error=str(exc))
        raise
    app.state.model_bundle = bundle
    logger.info("model_loaded", device=str(bundle.device), embedding_dim=bundle.embedding_dim)

    try:
        yield
    finally:
        logger.info("shutting_down")
        app.state.model_bundle = None


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Song-4-U inference-api",
        version="0.1.0",
        lifespan=lifespan,
    )

    # 미들웨어는 역순으로 dispatch 되므로 RequestContext 가 가장 바깥에 있도록 마지막에 추가.
    app.add_middleware(ApiKeyAuthMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["x-request-id"],
    )
    app.add_middleware(RequestContextMiddleware)

    register_exception_handlers(app)

    app.include_router(health.router)
    app.include_router(embed.router)
    app.include_router(classify.router)

    return app


app = create_app()


def main() -> None:
    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.PORT,
        log_level=settings.LOG_LEVEL,
        reload=False,
    )


if __name__ == "__main__":
    main()

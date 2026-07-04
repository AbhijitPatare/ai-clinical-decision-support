"""
Application entrypoint. Wires up FastAPI, CORS, exception handling,
and mounts the versioned API router.
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.config import settings
from app.core.logging import configure_logging, logger
from app.services.vector_store_service import ensure_collection_exists


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    logger.info(f"Starting {settings.APP_NAME} ({settings.APP_ENV})")
    try:
        ensure_collection_exists()
    except Exception as exc:
        logger.warning(f"Could not verify Qdrant collection at startup: {exc}")
    yield
    logger.info("Shutting down")


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "RAG-powered clinical decision support platform. Analyzes medical "
        "reports and generates explainable, citation-backed recommendations."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": exc.errors()},
    )


@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "ok", "app": settings.APP_NAME, "environment": settings.APP_ENV}


app.include_router(api_router, prefix=settings.API_V1_PREFIX)

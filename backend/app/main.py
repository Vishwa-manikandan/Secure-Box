import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import findings, github, projects, reports, scans
from app.core.config import settings
from app.database.session import engine
from app.models.all_models import Base
from app.services.scan_service import fail_interrupted_scans

logging.basicConfig(level=logging.INFO)
# httpx logs full addresses, and GitHub puts a temporary token in those of private downloads.
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("securebox")


@asynccontextmanager
async def lifespan(_: FastAPI):
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    await fail_interrupted_scans()
    yield
    await engine.dispose()


app = FastAPI(title="Securebox API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled error", exc_info=exc)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


for module in (projects, scans, findings, reports, github):
    app.include_router(module.router, prefix=settings.API_V1_STR)


@app.get("/")
async def root():
    return {"message": "Securebox API Active"}


@app.get("/health")
async def health():
    return {"status": "healthy"}

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pymongo.errors import PyMongoError

from app.config import get_settings
from app.database import get_mongo_client
from app.routers import vehicles

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        get_mongo_client().admin.command("ping")
    except PyMongoError:
        pass
    yield


app = FastAPI(
    title="Electric Vehicle Analytics API",
    description="Washington State EV population data — assignment API.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(vehicles.router, prefix="/api/v1")


@app.get("/health")
def health():
    return {"status": "ok", "db": get_settings().mongodb_db_name}


@app.get("/", include_in_schema=False)
def dashboard():
    """Single-page dashboard for the assignment APIs (same origin — no CORS setup)."""
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

from contextlib import asynccontextmanager

from fastapi import FastAPI
from pymongo.errors import PyMongoError

from app.config import get_settings
from app.database import get_mongo_client
from app.routers import vehicles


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

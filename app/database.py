from typing import Generator

from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database

from app.config import get_settings

_client: MongoClient | None = None


def get_mongo_client() -> MongoClient:
    global _client
    if _client is None:
        _client = MongoClient(
            get_settings().mongodb_uri,
            serverSelectionTimeoutMS=60_000,
            connectTimeoutMS=60_000,
            socketTimeoutMS=600_000,
        )
    return _client


def get_database() -> Database:
    return get_mongo_client()[get_settings().mongodb_db_name]


def get_vehicles_collection() -> Collection:
    return get_database()["vehicles"]


def mongo_client_dependency() -> Generator[MongoClient, None, None]:
    yield get_mongo_client()

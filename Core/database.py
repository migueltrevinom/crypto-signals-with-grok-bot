"""Async Mongo client. Beanie 2 needs PyMongo's AsyncMongoClient, not Motor."""

from typing import Any

from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

from Core.config import get_settings

_client: AsyncMongoClient | None = None


def get_client() -> AsyncMongoClient | None:
    return _client


def get_database() -> AsyncDatabase | None:
    if _client is None:
        return None
    return _client[get_settings().mongodb_db]


async def connect(models: list[type[Any]] | None = None) -> None:
    """Open Mongo and, when models are passed, init Beanie.

    Phase 1 calls this from the API lifespan and the worker. Not called now,
    so /health works with no database. `models` is the list from app.documents.
    """
    global _client
    settings = get_settings()
    _client = AsyncMongoClient(settings.mongodb_url, tz_aware=True)
    if models:
        from beanie import init_beanie

        await init_beanie(database=get_database(), document_models=models)


async def disconnect() -> None:
    global _client
    if _client is not None:
        await _client.close()
        _client = None

"""
Shared MongoDB access for the backend.

One AsyncMongoClient per process, created lazily on first use and reused for every
query; opening a new Atlas connection per call costs a DNS + TLS + auth round trip.
Uses PyMongo's native async API (Motor is deprecated).
"""

import logging
import os
from typing import Optional

from pymongo import ASCENDING, AsyncMongoClient
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.errors import PyMongoError

logger = logging.getLogger(__name__)

_client: Optional[AsyncMongoClient] = None


def _connection_string() -> str:
    uri = os.getenv("MONGODB_CONNECTION_STRING")
    if not uri:
        raise ValueError("Missing MONGODB_CONNECTION_STRING environment variable")
    uri = uri.strip().rstrip("/")
    if "?" not in uri:
        uri += "?retryWrites=true&w=majority"
    return uri


def get_client() -> AsyncMongoClient:
    global _client
    if _client is None:
        _client = AsyncMongoClient(
            _connection_string(),
            maxPoolSize=10,
            serverSelectionTimeoutMS=10000,
        )
    return _client


def users_collection() -> AsyncCollection:
    database_name = os.getenv("MONGODB_DATABASE_NAME", "users_auth")
    return get_client()[database_name]["users"]


async def ensure_indexes() -> None:
    """Index the fields every lookup filters on. Safe to run on every startup."""
    users = users_collection()
    # Automation reads/updates users by iris_email; login and signup by email and cnic
    await users.create_index([("iris_email", ASCENDING)], name="iris_email_1")
    for field in ("email", "cnic"):
        try:
            await users.create_index([(field, ASCENDING)], name=f"{field}_1", unique=True)
        except PyMongoError as e:
            # Existing duplicate rows block a unique index; fall back to a plain one
            logger.warning(f"[MongoDB] Unique index on {field} not created ({e}); using non-unique")
            await users.create_index([(field, ASCENDING)], name=f"{field}_1")


async def close_client() -> None:
    global _client
    if _client is not None:
        await _client.close()
        _client = None

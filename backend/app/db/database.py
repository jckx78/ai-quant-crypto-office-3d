"""Async SQLAlchemy database engine and session management."""

from __future__ import annotations

from typing import Any, Dict, Tuple
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings


class Base(DeclarativeBase):
    """Base declarative class for ORM models."""


def prepare_async_db_url(database_url: str) -> Tuple[str, Dict[str, Any]]:
    """Normalize PostgreSQL/Neon query parameters for SQLAlchemy + asyncpg."""
    connect_args: Dict[str, Any] = {}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        return database_url, connect_args

    parts = urlsplit(database_url)
    query_items = parse_qsl(parts.query, keep_blank_values=True)
    cleaned_items = []
    for k, v in query_items:
        kl = k.lower()
        if kl == "sslmode":
            if v.lower() not in ("disable", "allow", "prefer"):
                connect_args["ssl"] = "require"
            continue
        if kl == "channel_binding":
            continue
        cleaned_items.append((k, v))

    cleaned_url = urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urlencode(cleaned_items), parts.fragment)
    )
    return cleaned_url, connect_args


def _create_engine(database_url: str) -> AsyncEngine:
    cleaned_url, connect_args = prepare_async_db_url(database_url)
    return create_async_engine(
        cleaned_url,
        echo=False,
        future=True,
        pool_pre_ping=True,
        connect_args=connect_args,
    )


settings = get_settings()
engine: AsyncEngine = _create_engine(settings.database_url)
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def init_db(target_engine: AsyncEngine | None = None) -> None:
    """Create all database tables if they do not exist."""
    from app.db import models  # noqa: F401

    eng = target_engine or engine
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

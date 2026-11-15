"""Configure the SQLAlchemy engine and request-scoped sessions."""

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine,async_sessionmaker

from sqlalchemy.orm import sessionmaker


BASE_DIR = Path(__file__).resolve().parents[2]


load_dotenv(BASE_DIR / ".env")

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./shopping.db"
)
ASYNC_DATABASE_URL = os.getenv(
    "ASYNC_DATABASE_URL")
if not ASYNC_DATABASE_URL:
    if DATABASE_URL.startswith("postgresql+psycopg://"):
        ASYNC_DATABASE_URL = DATABASE_URL.replace("postgresql+psycopg://", "postgresql+asyncpg://",1)

    elif DATABASE_URL.startswith("sqlite:///"):
        ASYNC_DATABASE_URL = DATABASE_URL.replace("sqlite:///", "sqlite+aiosqlite:///", 1)

    else:
        raise ValueError("Unsupported DATABASE_URL scheme for async engine.")
# SQLite needs this option for FastAPI's request handling.
connect_args = (
    {"check_same_thread": False}
    if DATABASE_URL.startswith("sqlite")
    else {}
)

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True
)

# Each request or operation can obtain its own database session.
SessionLocal = sessionmaker(  
    bind=engine,
    autoflush=False,
    autocommit=False
)
async_engine = create_async_engine(
    ASYNC_DATABASE_URL,
    pool_pre_ping=True
)

AsyncSessionLocal = async_sessionmaker(bind=async_engine,class_=AsyncSession,expire_on_commit=False,autoflush=False)
       


def get_db():
    """Provide a database session and close it after use."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

async def get_async_db():
    """Provide an async database session and close it after use."""
    async with AsyncSessionLocal() as db:
        yield db

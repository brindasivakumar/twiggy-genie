import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# Locate the backend directory
BASE_DIR = Path(__file__).resolve().parents[2]

# Database configuration
# Priority: DATABASE_URL env var > fallback to SQLite
# This allows Render PostgreSQL to be used in production
# while keeping SQLite for local development.
DATABASE_URL_ENV = os.getenv("DATABASE_URL")

if DATABASE_URL_ENV:
    # Use PostgreSQL from Render (or any Postgres-compatible service)
    DATABASE_URL = DATABASE_URL_ENV
else:
    # Fall back to SQLite for local development
    DATABASE_URL = f"sqlite:///{(BASE_DIR / 'twiggy.db').as_posix()}"

if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = "postgresql://" + DATABASE_URL[len("postgres://"):]

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite:") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)

# Create database sessions
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

# Base class for all database models
class Base(DeclarativeBase):
    pass


# Dependency for FastAPI endpoints
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
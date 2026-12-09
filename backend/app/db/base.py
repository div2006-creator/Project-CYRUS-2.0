"""SQLAlchemy DeclarativeBase for CYRUS 2.0 ORM models."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Shared declarative base class for all forensic database models."""

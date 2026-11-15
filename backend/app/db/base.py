"""Define the shared SQLAlchemy declarative base."""

from sqlalchemy.orm import DeclarativeBase

# SQLAlchemy declarative bases provide mapped behavior through the metaclass.
# pylint: disable=too-few-public-methods
class Base(DeclarativeBase):
    """Base class that registers application ORM models in shared metadata."""

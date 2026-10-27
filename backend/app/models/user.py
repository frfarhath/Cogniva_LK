# backend/app/models/user.py
"""Application user, identified by a verified Clerk user ID. No passwords are stored."""

from typing import TYPE_CHECKING

from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.collection import Collection


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("clerk_user_id", name="uq_users_clerk_user_id"),)

    clerk_user_id: Mapped[str] = mapped_column(String(255), nullable=False)

    collections: Mapped[list["Collection"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan", passive_deletes=True
    )
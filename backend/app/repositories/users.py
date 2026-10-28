# backend/app/repositories/users.py
"""Persistence for application users."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User


def get_by_clerk_id(db: Session, clerk_user_id: str) -> User | None:
    return db.scalar(select(User).where(User.clerk_user_id == clerk_user_id))


def add(db: Session, clerk_user_id: str) -> User:
    """Insert a user and flush (the caller commits)."""
    user = User(clerk_user_id=clerk_user_id)
    db.add(user)
    db.flush()
    return user
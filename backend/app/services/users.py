# backend/app/services/users.py
"""User provisioning from verified Clerk identities."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import User
from app.repositories import users as users_repo


def get_or_create_user(db: Session, clerk_user_id: str) -> User:
    """Return the user for a verified Clerk ID, creating the row on first sight.

    Race-safe: if two first requests arrive together, the unique constraint on
    clerk_user_id makes one insert fail, and that request re-reads the winner's row.
    """
    user = users_repo.get_by_clerk_id(db, clerk_user_id)
    if user is not None:
        return user
    try:
        user = users_repo.add(db, clerk_user_id)
        db.commit()
    except IntegrityError:
        db.rollback()
        user = users_repo.get_by_clerk_id(db, clerk_user_id)
        if user is None:
            raise
    return user
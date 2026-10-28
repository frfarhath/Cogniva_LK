# backend/app/schemas/common.py
"""Shared response schemas."""

from pydantic import BaseModel


class Page[T](BaseModel):
    """A page of results with the total number of matches."""

    items: list[T]
    total: int
    limit: int
    offset: int
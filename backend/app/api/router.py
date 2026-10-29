# backend/app/api/router.py
"""Versioned API router. Later phases add their routers here."""

from fastapi import APIRouter

from app.api.routes import collections, documents, me, search, topics

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(me.router)
api_router.include_router(collections.router)
api_router.include_router(documents.router)
api_router.include_router(topics.router)
api_router.include_router(search.router)
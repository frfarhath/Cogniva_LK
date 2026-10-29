# backend/app/api/router.py
"""Versioned API router. Later phases add their routers here."""

from fastapi import APIRouter

from app.api.routes import (
    answers,
    attempts,
    collections,
    documents,
    evaluation,
    me,
    questions,
    search,
    topics,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(me.router)
api_router.include_router(collections.router)
api_router.include_router(documents.router)
api_router.include_router(topics.router)
api_router.include_router(search.router)
api_router.include_router(evaluation.router)
api_router.include_router(answers.router)
api_router.include_router(questions.router)
api_router.include_router(attempts.router)

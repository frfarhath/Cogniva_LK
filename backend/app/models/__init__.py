# backend/app/models/__init__.py
"""Import every model so Base.metadata is complete (needed by Alembic and tests)."""

from app.models.attempt import Attempt
from app.models.chat import ChatMessage
from app.models.collection import Collection
from app.models.document import Chunk, Document, DocumentPage
from app.models.embedding import ChunkEmbedding
from app.models.enums import DocumentStatus
from app.models.question import Question
from app.models.topic import DocumentSection, Topic, TopicAlias
from app.models.user import User

__all__ = [
    "Attempt",
    "ChatMessage",
    "Chunk",
    "ChunkEmbedding",
    "Collection",
    "Document",
    "DocumentPage",
    "DocumentSection",
    "DocumentStatus",
    "Question",
    "Topic",
    "TopicAlias",
    "User",
]

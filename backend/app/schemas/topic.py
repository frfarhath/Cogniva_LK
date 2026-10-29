# backend/app/schemas/topic.py
"""Request and response schemas for topics."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models import Topic


class TopicRename(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(min_length=1, max_length=200)


class TopicMerge(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_id: uuid.UUID = Field(description="The topic that receives this topic's sections.")


class TopicSummary(BaseModel):
    id: uuid.UUID
    collection_id: uuid.UUID
    name: str
    is_user_edited: bool
    document_count: int
    section_count: int
    created_at: datetime
    updated_at: datetime


class TopicSource(BaseModel):
    document_id: uuid.UUID
    document_filename: str
    section_title: str
    level: int
    start_page: int
    end_page: int
    method: str


class DocumentTopic(BaseModel):
    topic_id: uuid.UUID
    topic_name: str
    section_title: str
    level: int
    start_page: int
    end_page: int


class RefreshResponse(BaseModel):
    created: int
    removed: int
    total: int


def to_topic_summary(topic: Topic, document_count: int, section_count: int) -> TopicSummary:
    return TopicSummary(
        id=topic.id,
        collection_id=topic.collection_id,
        name=topic.name,
        is_user_edited=topic.is_user_edited,
        document_count=document_count,
        section_count=section_count,
        created_at=topic.created_at,
        updated_at=topic.updated_at,
    )
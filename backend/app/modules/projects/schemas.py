"""Pydantic schemas for Content Projects and Master Briefs."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.ai.schemas.brief import MasterBriefSchema

ProjectStatus = Literal[
    "research_pending",
    "researching",
    "brief_ready",
    "generating",
    "in_review",
    "completed",
    "archived",
]


class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=250)
    topic: str = Field(min_length=1, max_length=500)
    idea_id: uuid.UUID | None = None
    personal_experience: str | None = Field(default=None, max_length=10_000)


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=250)
    topic: str | None = Field(default=None, min_length=1, max_length=500)
    personal_experience: str | None = Field(default=None, max_length=10_000)
    status: ProjectStatus | None = None


class BriefUpdateRequest(BaseModel):
    master_brief: MasterBriefSchema


class ProjectResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    idea_id: uuid.UUID | None
    title: str
    topic: str
    personal_experience: str | None
    master_brief: dict[str, object] | None
    master_brief_version: int
    status: ProjectStatus
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

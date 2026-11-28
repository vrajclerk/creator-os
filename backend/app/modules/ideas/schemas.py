"""Pydantic schemas for Ideas module."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

InputType = Literal["idea", "url", "notes", "trend", "existing_content"]
IdeaStatus = Literal["inbox", "triaged", "converted", "archived"]


class IdeaCreate(BaseModel):
    input_type: InputType
    raw_input: str = Field(min_length=1, max_length=20_000)
    title: str | None = Field(default=None, max_length=250)
    tags: list[str] = Field(default_factory=list)


class IdeaUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=250)
    raw_input: str | None = Field(default=None, min_length=1, max_length=20_000)
    tags: list[str] | None = None
    status: IdeaStatus | None = None


class IdeaConvertRequest(BaseModel):
    title: str | None = Field(default=None, max_length=250)
    topic: str | None = Field(default=None, max_length=500)
    personal_experience: str | None = Field(default=None, max_length=10_000)


class IdeaResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    input_type: InputType
    raw_input: str
    normalized_url: str | None
    title: str | None
    tags: list[str]
    status: IdeaStatus
    duplicate_warning: bool = False
    existing_duplicate_id: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

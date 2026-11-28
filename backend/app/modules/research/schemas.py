"""Pydantic schemas for Research runs, sources, and claims."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ClaimClassification = Literal[
    "verified", "partially_verified", "opinion", "personal_experience", "unverified"
]


class StartResearchRequest(BaseModel):
    query: str | None = Field(default=None, max_length=500)
    urls: list[str] = Field(default_factory=list, max_length=10)
    include_web_search: bool = True


class ManualSourceCreate(BaseModel):
    url: str = Field(min_length=4, max_length=2000)


class ClaimUpdateRequest(BaseModel):
    classification: ClaimClassification | None = None
    human_verified: bool | None = None
    notes: str | None = Field(default=None, max_length=2000)
    source_ids: list[uuid.UUID] | None = None


class ResearchSourceResponse(BaseModel):
    id: uuid.UUID
    research_run_id: uuid.UUID
    url: str
    normalized_url: str
    title: str | None
    publisher: str | None
    retrieved_at: datetime
    reliability_category: str
    content_hash: str | None

    model_config = {"from_attributes": True}


class VerifiedClaimResponse(BaseModel):
    id: uuid.UUID
    research_run_id: uuid.UUID
    claim_text: str
    classification: ClaimClassification
    confidence: float | None
    human_verified: bool
    notes: str | None
    source_ids: list[uuid.UUID] = Field(default_factory=list)


class ResearchRunResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    job_id: uuid.UUID | None
    status: str
    query: str | None
    started_at: datetime | None
    completed_at: datetime | None
    error_message: str | None
    created_at: datetime
    sources: list[ResearchSourceResponse] = Field(default_factory=list)
    claims: list[VerifiedClaimResponse] = Field(default_factory=list)

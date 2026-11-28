"""Validated Pydantic schemas for Master Brief and claim extraction."""

import uuid
from typing import Literal

from pydantic import BaseModel, Field


class VerifiedFactItem(BaseModel):
    claim: str = Field(min_length=1)
    source_ids: list[uuid.UUID] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)


class PersonalExperienceSection(BaseModel):
    provided_by_user: bool = False
    details: str | None = None


class MasterBriefSchema(BaseModel):
    """Canonical structured Master Brief stored in content_projects.master_brief."""

    topic: str = Field(min_length=1)
    angle: str = Field(min_length=1)
    audience: list[str] = Field(default_factory=list)
    content_objective: Literal["educate", "story", "opinion", "discussion"] = "educate"
    technical_depth: Literal["beginner", "intermediate", "advanced"] = "intermediate"
    key_insights: list[str] = Field(default_factory=list)
    verified_facts: list[VerifiedFactItem] = Field(default_factory=list)
    opinions: list[str] = Field(default_factory=list)
    personal_experience: PersonalExperienceSection = Field(
        default_factory=PersonalExperienceSection
    )
    limitations: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    internal_link_candidates: list[str] = Field(default_factory=list)
    source_ids: list[uuid.UUID] = Field(default_factory=list)


class ExtractedClaimCandidate(BaseModel):
    claim_text: str = Field(min_length=3)
    classification: Literal[
        "verified", "partially_verified", "opinion", "personal_experience", "unverified"
    ] = "unverified"
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    source_indices: list[int] = Field(default_factory=list)
    notes: str | None = None


class ExtractedClaimsBatch(BaseModel):
    claims: list[ExtractedClaimCandidate] = Field(default_factory=list)

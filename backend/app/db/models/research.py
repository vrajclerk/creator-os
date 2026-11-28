"""Research runs, sources, verified claims, and claim-source link ORM models."""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ResearchRun(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "research_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','running','completed','failed')",
            name="status_valid",
        ),
        Index("ix_research_runs_project_created", "project_id", "created_at"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("content_projects.id", ondelete="CASCADE"), nullable=False
    )
    job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending")
    query: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False, default=dict)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ResearchSource(Base, UUIDPrimaryKeyMixin):
    __tablename__ = "research_sources"
    __table_args__ = (
        UniqueConstraint("research_run_id", "normalized_url", name="uq_run_normalized_url"),
        CheckConstraint(
            "reliability_category IN ('official_docs','engineering_blog','community',"
            "'news','paper','user_note','unknown')",
            name="reliability_category_valid",
        ),
        Index("ix_research_sources_norm_url_retrieved", "normalized_url", "retrieved_at"),
    )

    research_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("research_runs.id", ondelete="CASCADE"), nullable=False
    )
    url: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_url: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    publisher: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    extracted_content: Mapped[str | None] = mapped_column(Text, nullable=True)
    reliability_category: Mapped[str] = mapped_column(Text, nullable=False, default="unknown")
    content_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_metadata: Mapped[dict[str, object]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict
    )


class VerifiedClaim(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "verified_claims"
    __table_args__ = (
        CheckConstraint(
            "classification IN ('verified','partially_verified','opinion',"
            "'personal_experience','unverified')",
            name="classification_valid",
        ),
        CheckConstraint("confidence IS NULL OR (confidence >= 0 AND confidence <= 1)", name="conf"),
        Index("ix_verified_claims_run_classification", "research_run_id", "classification"),
    )

    research_run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("research_runs.id", ondelete="CASCADE"), nullable=False
    )
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    classification: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    human_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class ClaimSource(Base):
    __tablename__ = "claim_sources"
    __table_args__ = (
        CheckConstraint(
            "support_type IN ('supporting','contradicting','context')",
            name="support_type_valid",
        ),
    )

    claim_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("verified_claims.id", ondelete="CASCADE"),
        primary_key=True,
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("research_sources.id", ondelete="CASCADE"),
        primary_key=True,
    )
    support_type: Mapped[str] = mapped_column(Text, nullable=False, default="supporting")
    excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)

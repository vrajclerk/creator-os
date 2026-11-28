"""Identity, writing profile, and prompt template ORM models."""

import uuid

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class User(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('owner')", name="role_valid"),)

    email: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(Text, nullable=False, default="owner")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class WritingProfile(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "writing_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    persona_summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    experience_context: Mapped[str | None] = mapped_column(Text, nullable=True)
    tone_guidelines: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False, default=dict)
    preferred_topics: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, default=list
    )
    avoid_phrases: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)
    cta_preferences: Mapped[dict[str, object]] = mapped_column(JSONB, nullable=False, default=dict)
    pending_proposals: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class PromptTemplate(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "prompt_templates"
    __table_args__ = (
        UniqueConstraint("prompt_key", "version", name="uq_prompt_key_version"),
        CheckConstraint("model_tier IN ('fast', 'standard', 'editorial')", name="model_tier_valid"),
        Index(
            "ix_prompt_templates_active_key",
            "prompt_key",
            unique=True,
            postgresql_where="is_active = true",
        ),
    )

    prompt_key: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    system_instructions: Mapped[str] = mapped_column(Text, nullable=False)
    user_template: Mapped[str] = mapped_column(Text, nullable=False)
    output_schema_version: Mapped[str] = mapped_column(Text, nullable=False, default="1.0")
    model_tier: Mapped[str] = mapped_column(Text, nullable=False, default="standard")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

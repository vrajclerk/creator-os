"""Ideas and content project ORM models."""

import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Idea(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "ideas"
    __table_args__ = (
        CheckConstraint(
            "input_type IN ('idea','url','notes','trend','existing_content')",
            name="input_type_valid",
        ),
        CheckConstraint(
            "status IN ('inbox','triaged','converted','archived')",
            name="status_valid",
        ),
        Index("ix_ideas_user_status_created", "user_id", "status", "created_at"),
        Index("ix_ideas_user_input_hash", "user_id", "input_hash"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    input_type: Mapped[str] = mapped_column(Text, nullable=False)
    raw_input: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    input_hash: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    tags: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="inbox")


class ContentProject(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "content_projects"
    __table_args__ = (
        CheckConstraint(
            "status IN ('research_pending','researching','brief_ready','generating',"
            "'in_review','completed','archived')",
            name="status_valid",
        ),
        Index("ix_content_projects_user_status_created", "user_id", "status", "created_at"),
        Index("ix_content_projects_idea_id", "idea_id"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    idea_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ideas.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    topic: Mapped[str] = mapped_column(Text, nullable=False)
    personal_experience: Mapped[str | None] = mapped_column(Text, nullable=True)
    master_brief: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    master_brief_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="research_pending")

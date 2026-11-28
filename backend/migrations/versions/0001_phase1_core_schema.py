"""Phase 1 core schema: users, profiles, prompts, ideas, projects, jobs, research.

Revision ID: 0001_phase1_core
Revises:
Create Date: 2026-11-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_phase1_core"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.Text(), nullable=False, unique=True),
        sa.Column("display_name", sa.Text(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False, server_default="owner"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("role IN ('owner')", name="ck_users_role_valid"),
    )

    op.create_table(
        "writing_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("persona_summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("experience_context", sa.Text(), nullable=True),
        sa.Column("tone_guidelines", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("preferred_topics", postgresql.ARRAY(sa.Text()), nullable=False, server_default=sa.text("'{}'::text[]")),
        sa.Column("avoid_phrases", postgresql.ARRAY(sa.Text()), nullable=False, server_default=sa.text("'{}'::text[]")),
        sa.Column("cta_preferences", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("pending_proposals", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "prompt_templates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("prompt_key", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("system_instructions", sa.Text(), nullable=False),
        sa.Column("user_template", sa.Text(), nullable=False),
        sa.Column("output_schema_version", sa.Text(), nullable=False, server_default="1.0"),
        sa.Column("model_tier", sa.Text(), nullable=False, server_default="standard"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("prompt_key", "version", name="uq_prompt_key_version"),
        sa.CheckConstraint("model_tier IN ('fast', 'standard', 'editorial')", name="ck_prompt_templates_model_tier_valid"),
    )
    op.create_index(
        "ix_prompt_templates_active_key",
        "prompt_templates",
        ["prompt_key"],
        unique=True,
        postgresql_where=sa.text("is_active = true"),
    )

    op.create_table(
        "ideas",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("input_type", sa.Text(), nullable=False),
        sa.Column("raw_input", sa.Text(), nullable=False),
        sa.Column("normalized_url", sa.Text(), nullable=True),
        sa.Column("input_hash", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("tags", postgresql.ARRAY(sa.Text()), nullable=False, server_default=sa.text("'{}'::text[]")),
        sa.Column("status", sa.Text(), nullable=False, server_default="inbox"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("input_type IN ('idea','url','notes','trend','existing_content')", name="ck_ideas_input_type_valid"),
        sa.CheckConstraint("status IN ('inbox','triaged','converted','archived')", name="ck_ideas_status_valid"),
    )
    op.create_index("ix_ideas_user_status_created", "ideas", ["user_id", "status", "created_at"])
    op.create_index("ix_ideas_user_input_hash", "ideas", ["user_id", "input_hash"])

    op.create_table(
        "content_projects",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("idea_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("ideas.id", ondelete="SET NULL"), nullable=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("topic", sa.Text(), nullable=False),
        sa.Column("personal_experience", sa.Text(), nullable=True),
        sa.Column("master_brief", postgresql.JSONB(), nullable=True),
        sa.Column("master_brief_version", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.Text(), nullable=False, server_default="research_pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "status IN ('research_pending','researching','brief_ready','generating','in_review','completed','archived')",
            name="ck_content_projects_status_valid",
        ),
    )
    op.create_index("ix_content_projects_user_status_created", "content_projects", ["user_id", "status", "created_at"])
    op.create_index("ix_content_projects_idea_id", "content_projects", ["idea_id"])

    op.create_table(
        "jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("job_type", sa.Text(), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("content_projects.id", ondelete="CASCADE"), nullable=True),
        sa.Column("variant_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("payload", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("result", postgresql.JSONB(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False, server_default="queued"),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("run_after", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("locked_by", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.Text(), nullable=True, unique=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("error_class", sa.Text(), nullable=True),
        sa.Column("correlation_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "job_type IN ('research_project','generate_master_brief','generate_linkedin_variant',"
            "'generate_portfolio_variant','generate_external_variant','regenerate_section',"
            "'generate_media_asset','export_carousel_pdf','sync_publication_metrics',"
            "'generate_weekly_report','discover_trends')",
            name="ck_jobs_job_type_valid",
        ),
        sa.CheckConstraint(
            "status IN ('queued','running','succeeded','failed','cancelled','dead_letter')",
            name="ck_jobs_status_valid",
        ),
    )
    op.create_index("ix_jobs_claim_queue", "jobs", ["status", "run_after", "priority", "created_at"])
    op.create_index("ix_jobs_project_created", "jobs", ["project_id", "created_at"])

    op.create_table(
        "research_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("content_projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("job_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.Text(), nullable=False, server_default="pending"),
        sa.Column("query", sa.Text(), nullable=True),
        sa.Column("summary", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("status IN ('pending','running','completed','failed')", name="ck_research_runs_status_valid"),
    )
    op.create_index("ix_research_runs_project_created", "research_runs", ["project_id", "created_at"])

    op.create_table(
        "research_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("research_run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("research_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("normalized_url", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("publisher", sa.Text(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("extracted_content", sa.Text(), nullable=True),
        sa.Column("reliability_category", sa.Text(), nullable=False, server_default="unknown"),
        sa.Column("content_hash", sa.Text(), nullable=True),
        sa.Column("metadata", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.UniqueConstraint("research_run_id", "normalized_url", name="uq_run_normalized_url"),
        sa.CheckConstraint(
            "reliability_category IN ('official_docs','engineering_blog','community','news','paper','user_note','unknown')",
            name="ck_research_sources_reliability_category_valid",
        ),
    )
    op.create_index("ix_research_sources_norm_url_retrieved", "research_sources", ["normalized_url", "retrieved_at"])

    op.create_table(
        "verified_claims",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("research_run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("research_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("claim_text", sa.Text(), nullable=False),
        sa.Column("classification", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Numeric(5, 2), nullable=True),
        sa.Column("human_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "classification IN ('verified','partially_verified','opinion','personal_experience','unverified')",
            name="ck_verified_claims_classification_valid",
        ),
        sa.CheckConstraint("confidence IS NULL OR (confidence >= 0 AND confidence <= 1)", name="ck_verified_claims_conf"),
    )
    op.create_index("ix_verified_claims_run_classification", "verified_claims", ["research_run_id", "classification"])

    op.create_table(
        "claim_sources",
        sa.Column("claim_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("verified_claims.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("research_sources.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("support_type", sa.Text(), nullable=False, server_default="supporting"),
        sa.Column("excerpt", sa.Text(), nullable=True),
        sa.CheckConstraint("support_type IN ('supporting','contradicting','context')", name="ck_claim_sources_support_type_valid"),
    )


def downgrade() -> None:
    op.drop_table("claim_sources")
    op.drop_index("ix_verified_claims_run_classification", table_name="verified_claims")
    op.drop_table("verified_claims")
    op.drop_index("ix_research_sources_norm_url_retrieved", table_name="research_sources")
    op.drop_table("research_sources")
    op.drop_index("ix_research_runs_project_created", table_name="research_runs")
    op.drop_table("research_runs")
    op.drop_index("ix_jobs_project_created", table_name="jobs")
    op.drop_index("ix_jobs_claim_queue", table_name="jobs")
    op.drop_table("jobs")
    op.drop_index("ix_content_projects_idea_id", table_name="content_projects")
    op.drop_index("ix_content_projects_user_status_created", table_name="content_projects")
    op.drop_table("content_projects")
    op.drop_index("ix_ideas_user_input_hash", table_name="ideas")
    op.drop_index("ix_ideas_user_status_created", table_name="ideas")
    op.drop_table("ideas")
    op.drop_index("ix_prompt_templates_active_key", table_name="prompt_templates")
    op.drop_table("prompt_templates")
    op.drop_table("writing_profiles")
    op.drop_table("users")

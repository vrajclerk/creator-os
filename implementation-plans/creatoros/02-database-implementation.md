# 02 - Database Implementation Plan

## 1. Objective

Design and specify the complete, production-ready PostgreSQL database schema for CreatorOS—resolving missing tables, foreign keys, approval bindings, media reuse relationships, durable job locking, and index gaps identified in `creatoros-implementation-docs/database/data-model.md`.

*Constraint reminder: Do not execute migrations or alter any database during this planning phase.*

---

## 2. Existing Implementation Analysis

- **Existing Database**: None exists in `D:\AI Content Generator`.
- **Specification Review (`creatoros-implementation-docs/database/data-model.md`)**:
  - Lists 19 core tables in §2 (`users`, `writing_profiles`, `writing_samples`, `ideas`, `content_projects`, `research_runs`, `research_sources`, `verified_claims`, `claim_sources`, `content_variants`, `content_versions`, `prompt_templates`, `media_assets`, `publishing_destinations`, `publish_jobs`, `publication_records`, `analytics_snapshots`, `content_feedback`, `automation_runs`).
  - However, §4 SQL only defines 12 tables and omits `users`, `writing_profiles`, `writing_samples`, `prompt_templates`, `content_feedback`, `jobs`/`automation_runs`, and `approval_events`.
  - **Identified Schema Gaps**:
    1. **Missing Ownership FKs**: `ideas.user_id`, `content_projects.user_id`, and `publishing_destinations.user_id` lack `REFERENCES users(id)`.
    2. **Weak Approval Binding**: `content_variants` lacks `current_version_id`, `approved_version_id`, `approved_at`, `approved_by`. Without `approved_version_id`, publishing cannot enforce at DB level that the exact approved version is dispatched.
    3. **External Platform Collision Risk**: Multiple external targets (DEV.to + Hashnode + Medium) need distinct variants on one project; `platform` must distinguish specific target platforms (`linkedin`, `portfolio`, `devto`, `hashnode`, `medium`, `dailydotdev`) rather than only generic `'external'`.
    4. **Media Reuse Limitation**: `media_assets.variant_id` only allows 1-to-many ownership, preventing one featured image from being attached to Portfolio, DEV.to, and LinkedIn variants, and lacks `parent_asset_id` / `variant_role` to trace derived crops/exports back to originals.
    5. **Missing Provenance on Versions**: `content_versions` does not record `prompt_template_id`, `model_provider`, `model_name`, `token_usage`, or `content_hash`.
    6. **Publish Job & Record Gaps**: `publish_jobs` lacks `payload_hash`, `attempts`, `max_attempts`, `run_after`, `locked_at`, `locked_by`, and a partial unique constraint preventing concurrent duplicate jobs for the same `(variant_id, version_id, destination_id)`. `publication_records` lacks direct `variant_id`, `version_id`, and `destination_id` FKs.
    7. **Missing General Durable `jobs` Table**: Needed for `research_project`, `generate_master_brief`, `generate_*_variant`, `generate_media_asset`, `sync_publication_metrics`, and `generate_weekly_report` (`backend-design.md` §5).

---

## 3. Required Changes

1. Adopt **SQLAlchemy 2.x** declarative models + **Alembic** migrations under `backend/migrations/`.
2. Implement all 20 relational tables (adding `approval_events` and `variant_media_assets`) with strict foreign keys, `ON DELETE` rules, `CHECK` constraints on status/enum fields, `TIMESTAMPTZ` UTC defaults, and composite/partial indexes.
3. Enable `pgvector` extension (`CREATE EXTENSION IF NOT EXISTS vector`) for `writing_samples` and `content_variants` semantic embeddings (768-dim default or configurable dimension aligned to embedding model).

---

## 4. Proposed Implementation

### 4.1 Complete Entity-Relationship Overview

```mermaid
erDiagram
    USERS ||--o| WRITING_PROFILES : owns
    USERS ||--o{ WRITING_SAMPLES : owns
    USERS ||--o{ IDEAS : creates
    USERS ||--o{ CONTENT_PROJECTS : owns
    USERS ||--o{ PUBLISHING_DESTINATIONS : configures
    IDEAS ||--o{ CONTENT_PROJECTS : starts
    CONTENT_PROJECTS ||--o{ RESEARCH_RUNS : executes
    RESEARCH_RUNS ||--o{ RESEARCH_SOURCES : collects
    RESEARCH_RUNS ||--o{ VERIFIED_CLAIMS : extracts
    VERIFIED_CLAIMS ||--o{ CLAIM_SOURCES : supported_by
    RESEARCH_SOURCES ||--o{ CLAIM_SOURCES : supports
    CONTENT_PROJECTS ||--o{ CONTENT_VARIANTS : contains
    CONTENT_VARIANTS ||--o{ CONTENT_VERSIONS : versions
    PROMPT_TEMPLATES ||--o{ CONTENT_VERSIONS : guides
    CONTENT_VARIANTS ||--o{ APPROVAL_EVENTS : audits
    CONTENT_PROJECTS ||--o{ MEDIA_ASSETS : owns
    MEDIA_ASSETS ||--o{ MEDIA_ASSETS : derives
    CONTENT_VARIANTS ||--o{ VARIANT_MEDIA_ASSETS : links
    MEDIA_ASSETS ||--o{ VARIANT_MEDIA_ASSETS : attached_to
    CONTENT_VARIANTS ||--o{ CONTENT_FEEDBACK : receives
    CONTENT_VARIANTS ||--o{ PUBLISH_JOBS : schedules
    PUBLISHING_DESTINATIONS ||--o{ PUBLISH_JOBS : targets
    PUBLISH_JOBS ||--o| PUBLICATION_RECORDS : produces
    PUBLICATION_RECORDS ||--o{ ANALYTICS_SNAPSHOTS : records
    USERS ||--o{ JOBS : enqueues
```

### 4.2 Final Proposed Database Schema (20 Tables)

1. **`users`**
   - `id UUID PRIMARY KEY`, `email TEXT NOT NULL UNIQUE`, `password_hash TEXT`, `display_name TEXT NOT NULL`, `role TEXT NOT NULL DEFAULT 'owner' CHECK (role IN ('owner'))`, `is_active BOOLEAN NOT NULL DEFAULT TRUE`, `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`, `updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`.
2. **`writing_profiles`**
   - `id UUID PRIMARY KEY`, `user_id UUID NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE`, `persona_summary TEXT NOT NULL`, `experience_context TEXT`, `tone_guidelines JSONB NOT NULL DEFAULT '{}'`, `preferred_topics TEXT[] NOT NULL DEFAULT '{}'`, `avoid_phrases TEXT[] NOT NULL DEFAULT '{}'`, `cta_preferences JSONB NOT NULL DEFAULT '{}'`, `pending_proposals JSONB NOT NULL DEFAULT '[]'`, `version INTEGER NOT NULL DEFAULT 1`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`.
3. **`writing_samples`**
   - `id UUID PRIMARY KEY`, `user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`, `source_variant_id UUID REFERENCES content_variants(id) ON DELETE SET NULL`, `platform TEXT NOT NULL`, `title TEXT`, `body_text TEXT NOT NULL`, `tags TEXT[] NOT NULL DEFAULT '{}'`, `is_approved BOOLEAN NOT NULL DEFAULT TRUE`, `embedding VECTOR(768)`, `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`.
   - Index: HNSW or IVFFlat index on `embedding` (`vector_cosine_ops`) added once rows exist / in Phase 4 migration.
4. **`ideas`**
   - `id UUID PRIMARY KEY`, `user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`, `input_type TEXT NOT NULL CHECK (input_type IN ('idea','url','notes','trend','existing_content'))`, `raw_input TEXT NOT NULL`, `normalized_url TEXT`, `input_hash TEXT NOT NULL`, `title TEXT`, `tags TEXT[] NOT NULL DEFAULT '{}'`, `status TEXT NOT NULL DEFAULT 'inbox' CHECK (status IN ('inbox','triaged','converted','archived'))`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`.
   - Indexes: `(user_id, status, created_at DESC)`, `(user_id, input_hash)`.
5. **`content_projects`**
   - `id UUID PRIMARY KEY`, `user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`, `idea_id UUID REFERENCES ideas(id) ON DELETE SET NULL`, `title TEXT NOT NULL`, `topic TEXT NOT NULL`, `personal_experience TEXT`, `master_brief JSONB`, `master_brief_version INTEGER NOT NULL DEFAULT 0`, `status TEXT NOT NULL DEFAULT 'research_pending' CHECK (status IN ('research_pending','researching','brief_ready','generating','in_review','completed','archived'))`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`.
   - Indexes: `(user_id, status, created_at DESC)`, `(idea_id)`.
6. **`research_runs`**
   - `id UUID PRIMARY KEY`, `project_id UUID NOT NULL REFERENCES content_projects(id) ON DELETE CASCADE`, `job_id UUID REFERENCES jobs(id) ON DELETE SET NULL`, `status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','running','completed','failed'))`, `query TEXT`, `summary JSONB NOT NULL DEFAULT '{}'`, `started_at TIMESTAMPTZ`, `completed_at TIMESTAMPTZ`, `error_message TEXT`, `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`.
   - Index: `(project_id, created_at DESC)`.
7. **`research_sources`**
   - `id UUID PRIMARY KEY`, `research_run_id UUID NOT NULL REFERENCES research_runs(id) ON DELETE CASCADE`, `url TEXT NOT NULL`, `normalized_url TEXT NOT NULL`, `title TEXT`, `publisher TEXT`, `published_at TIMESTAMPTZ`, `retrieved_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),` `extracted_content TEXT`, `reliability_category TEXT NOT NULL DEFAULT 'unknown' CHECK (reliability_category IN ('official_docs','engineering_blog','community','news','paper','user_note','unknown'))`, `content_hash TEXT`, `metadata JSONB NOT NULL DEFAULT '{}'`.
   - Constraints & Indexes: `UNIQUE (research_run_id, normalized_url)`, index `(normalized_url, retrieved_at DESC)` for extraction caching.
8. **`verified_claims`**
   - `id UUID PRIMARY KEY`, `research_run_id UUID NOT NULL REFERENCES research_runs(id) ON DELETE CASCADE`, `claim_text TEXT NOT NULL`, `classification TEXT NOT NULL CHECK (classification IN ('verified','partially_verified','opinion','personal_experience','unverified'))`, `confidence NUMERIC(5,2) CHECK (confidence >= 0 AND confidence <= 1)`, `human_verified BOOLEAN NOT NULL DEFAULT FALSE`, `notes TEXT`, `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`, `updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`.
   - Index: `(research_run_id, classification)`.
9. **`claim_sources`**
   - `claim_id UUID NOT NULL REFERENCES verified_claims(id) ON DELETE CASCADE`, `source_id UUID NOT NULL REFERENCES research_sources(id) ON DELETE CASCADE`, `support_type TEXT NOT NULL DEFAULT 'supporting' CHECK (support_type IN ('supporting','contradicting','context'))`, `excerpt TEXT`, `PRIMARY KEY (claim_id, source_id)`.
10. **`prompt_templates`**
    - `id UUID PRIMARY KEY`, `prompt_key TEXT NOT NULL`, `version INTEGER NOT NULL`, `system_instructions TEXT NOT NULL`, `user_template TEXT NOT NULL`, `output_schema_version TEXT NOT NULL`, `model_tier TEXT NOT NULL DEFAULT 'standard' CHECK (model_tier IN ('fast','standard','editorial'))`, `is_active BOOLEAN NOT NULL DEFAULT FALSE`, `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`.
    - Constraints: `UNIQUE (prompt_key, version)`, partial unique index `UNIQUE (prompt_key) WHERE is_active = TRUE`.
11. **`content_variants`**
    - `id UUID PRIMARY KEY`, `project_id UUID NOT NULL REFERENCES content_projects(id) ON DELETE CASCADE`, `user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`, `platform TEXT NOT NULL CHECK (platform IN ('linkedin','portfolio','devto','hashnode','medium','dailydotdev'))`, `content_type TEXT NOT NULL CHECK (content_type IN ('linkedin_text','linkedin_image','linkedin_carousel','portfolio_article','external_article'))`, `title TEXT`, `body_markdown TEXT`, `metadata JSONB NOT NULL DEFAULT '{}'`, `status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','generating','review','editing','approved','scheduled','publishing','published','publish_failed','failed','archived'))`, `current_version INTEGER NOT NULL DEFAULT 1`, `current_version_id UUID`, `approved_version_id UUID`, `approved_at TIMESTAMPTZ`, `approved_by UUID REFERENCES users(id) ON DELETE SET NULL`, `quality_score NUMERIC(5,2)`, `quality_warnings JSONB NOT NULL DEFAULT '[]'`, `content_hash TEXT`, `embedding VECTOR(768)`, `created_at TIMESTAMPTZ`, `updated_at TIMESTAMPTZ`.
    - FKs to `content_versions(id)` (`current_version_id`, `approved_version_id`) added via `ALTER TABLE ... DEFERRABLE INITIALLY DEFERRED` or nullable post-creation to avoid circular insert deadlock.
    - Indexes: `UNIQUE (project_id, platform)` (or allow multiple variants per platform only if explicitly desired — making `(project_id, platform)` unique initially enforces 1 variant per destination platform per project cleanly), `(user_id, status, updated_at DESC)`, `(content_hash)`.
12. **`content_versions`**
    - `id UUID PRIMARY KEY`, `variant_id UUID NOT NULL REFERENCES content_variants(id) ON DELETE CASCADE`, `version_number INTEGER NOT NULL`, `title TEXT`, `body_markdown TEXT`, `metadata JSONB NOT NULL DEFAULT '{}'`, `change_reason TEXT`, `created_by TEXT NOT NULL CHECK (created_by IN ('ai','user','system'))`, `prompt_template_id UUID REFERENCES prompt_templates(id) ON DELETE SET NULL`, `model_provider TEXT`, `model_name TEXT`, `token_usage JSONB`, `content_hash TEXT`, `is_immutable BOOLEAN NOT NULL DEFAULT FALSE`, `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`.
    - Constraints: `UNIQUE (variant_id, version_number)`.
13. **`approval_events`**
    - `id UUID PRIMARY KEY`, `variant_id UUID NOT NULL REFERENCES content_variants(id) ON DELETE CASCADE`, `version_id UUID NOT NULL REFERENCES content_versions(id) ON DELETE CASCADE`, `user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`, `action TEXT NOT NULL CHECK (action IN ('approved','rejected','invalidated'))`, `reason TEXT`, `acknowledged_warnings JSONB NOT NULL DEFAULT '[]'`, `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`.
    - Index: `(variant_id, created_at DESC)`.
14. **`media_assets`**
    - `id UUID PRIMARY KEY`, `project_id UUID NOT NULL REFERENCES content_projects(id) ON DELETE CASCADE`, `user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`, `parent_asset_id UUID REFERENCES media_assets(id) ON DELETE SET NULL`, `asset_type TEXT NOT NULL CHECK (asset_type IN ('uploaded_original','generated_master','resized_variant','carousel_slide','exported_pdf','featured_image','diagram_svg'))`, `storage_key TEXT NOT NULL UNIQUE`, `mime_type TEXT NOT NULL`, `width INTEGER`, `height INTEGER`, `file_size_bytes BIGINT NOT NULL CHECK (file_size_bytes > 0)`, `checksum_sha256 TEXT`, `alt_text TEXT`, `metadata JSONB NOT NULL DEFAULT '{}'`, `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`.
    - Index: `(project_id, asset_type)`, `(parent_asset_id)`.
15. **`variant_media_assets`**
    - `variant_id UUID NOT NULL REFERENCES content_variants(id) ON DELETE CASCADE`, `asset_id UUID NOT NULL REFERENCES media_assets(id) ON DELETE CASCADE`, `role TEXT NOT NULL CHECK (role IN ('featured','inline','carousel_slide','carousel_pdf','attachment'))`, `sort_order INTEGER NOT NULL DEFAULT 0`, `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`, `PRIMARY KEY (variant_id, asset_id, role)`.
16. **`publishing_destinations`**
    - `id UUID PRIMARY KEY`, `user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`, `provider TEXT NOT NULL CHECK (provider IN ('payload_cms','buffer','devto','hashnode','github','medium_manual','dailydotdev'))`, `display_name TEXT NOT NULL`, `external_account_id TEXT`, `encrypted_credentials TEXT`, `credential_reference TEXT`, `capabilities JSONB NOT NULL DEFAULT '{}'`, `config JSONB NOT NULL DEFAULT '{}'`, `is_active BOOLEAN NOT NULL DEFAULT TRUE`, `last_verified_at TIMESTAMPTZ`, `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`, `updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`.
    - Constraint: `UNIQUE (user_id, provider, external_account_id)`.
17. **`publish_jobs`**
    - `id UUID PRIMARY KEY`, `user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`, `variant_id UUID NOT NULL REFERENCES content_variants(id) ON DELETE CASCADE`, `version_id UUID NOT NULL REFERENCES content_versions(id) ON DELETE RESTRICT`, `destination_id UUID NOT NULL REFERENCES publishing_destinations(id) ON DELETE RESTRICT`, `action TEXT NOT NULL DEFAULT 'publish' CHECK (action IN ('create_draft','publish','schedule','update'))`, `scheduled_at TIMESTAMPTZ`, `status TEXT NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','running','succeeded','failed','cancelled'))`, `idempotency_key TEXT NOT NULL UNIQUE`, `payload_hash TEXT NOT NULL`, `attempts INTEGER NOT NULL DEFAULT 0`, `max_attempts INTEGER NOT NULL DEFAULT 3`, `run_after TIMESTAMPTZ NOT NULL DEFAULT NOW()`, `locked_at TIMESTAMPTZ`, `locked_by TEXT`, `last_error TEXT`, `error_class TEXT`, `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`, `updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`.
    - Indexes: `(status, run_after, scheduled_at)`, `(variant_id, created_at DESC)`, partial unique index `UNIQUE (variant_id, version_id, destination_id, action) WHERE status IN ('queued','running','succeeded')`.
18. **`publication_records`**
    - `id UUID PRIMARY KEY`, `publish_job_id UUID NOT NULL UNIQUE REFERENCES publish_jobs(id) ON DELETE RESTRICT`, `variant_id UUID NOT NULL REFERENCES content_variants(id) ON DELETE RESTRICT`, `version_id UUID NOT NULL REFERENCES content_versions(id) ON DELETE RESTRICT`, `destination_id UUID NOT NULL REFERENCES publishing_destinations(id) ON DELETE RESTRICT`, `provider TEXT NOT NULL`, `external_post_id TEXT`, `published_url TEXT`, `remote_status TEXT NOT NULL DEFAULT 'published' CHECK (remote_status IN ('draft','scheduled','published','updated')), `published_at TIMESTAMPTZ`, `response_metadata JSONB NOT NULL DEFAULT '{}'`, `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`, `updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`.
    - Indexes: `(variant_id, created_at DESC)`, `(destination_id, external_post_id)`.
19. **`analytics_snapshots`**
    - `id UUID PRIMARY KEY`, `publication_id UUID NOT NULL REFERENCES publication_records(id) ON DELETE CASCADE`, `captured_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`, `source TEXT NOT NULL DEFAULT 'api' CHECK (source IN ('api','manual'))`, `metrics JSONB NOT NULL DEFAULT '{}'`.
    - Index: `(publication_id, captured_at DESC)`.
20. **`content_feedback`**
    - `id UUID PRIMARY KEY`, `user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`, `variant_id UUID NOT NULL REFERENCES content_variants(id) ON DELETE CASCADE`, `version_id UUID REFERENCES content_versions(id) ON DELETE SET NULL`, `rating INTEGER CHECK (rating BETWEEN 1 AND 5)`, `feedback_type TEXT NOT NULL CHECK (feedback_type IN ('tone','accuracy','hook','structure','general'))`, `comment TEXT`, `edit_diff_summary JSONB`, `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`.
21. **`jobs`** (Generalized Durable Job Table for non-publish async tasks & automation audit)
    - `id UUID PRIMARY KEY`, `user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`, `job_type TEXT NOT NULL CHECK (job_type IN ('research_project','generate_master_brief','generate_linkedin_variant','generate_portfolio_variant','generate_external_variant','regenerate_section','generate_media_asset','export_carousel_pdf','sync_publication_metrics','generate_weekly_report','discover_trends'))`, `project_id UUID REFERENCES content_projects(id) ON DELETE CASCADE`, `variant_id UUID REFERENCES content_variants(id) ON DELETE CASCADE`, `payload JSONB NOT NULL DEFAULT '{}'`, `result JSONB`, `status TEXT NOT NULL DEFAULT 'queued' CHECK (status IN ('queued','running','succeeded','failed','cancelled','dead_letter'))`, `priority INTEGER NOT NULL DEFAULT 0`, `attempts INTEGER NOT NULL DEFAULT 0`, `max_attempts INTEGER NOT NULL DEFAULT 3`, `run_after TIMESTAMPTZ NOT NULL DEFAULT NOW()`, `locked_at TIMESTAMPTZ`, `locked_by TEXT`, `idempotency_key TEXT UNIQUE`, `last_error TEXT`, `error_class TEXT`, `correlation_id UUID NOT NULL`, `created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`, `updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()`.
    - Index: `(status, run_after, priority DESC, created_at ASC)` for worker `SKIP LOCKED` claim query.

### 4.3 Migration & Transaction Strategy

- **Migration Chain**:
  - `0001_initial_extensions_and_users`: `vector` extension, `users`, `writing_profiles`, `prompt_templates`.
  - `0002_ideas_projects_research`: `ideas`, `content_projects`, `jobs`, `research_runs`, `research_sources`, `verified_claims`, `claim_sources`.
  - `0003_content_variants_versions_approvals`: `content_variants`, `content_versions`, `approval_events`, `content_feedback`, `writing_samples`.
  - `0004_media_and_publishing`: `media_assets`, `variant_media_assets`, `publishing_destinations`, `publish_jobs`, `publication_records`, `analytics_snapshots`.
  - `0005_pgvector_indexes`: HNSW cosine indexes on `writing_samples.embedding` and `content_variants.embedding` (separate migration so environments without `pgvector` can be flagged cleanly or provisioned with `pgvector/pgvector:pg16`).
- **Concurrency Rules**:
  - Variant edits pass `expected_version` and execute `UPDATE content_variants SET ... WHERE id = :id AND current_version = :expected_version` inside a transaction; 0 updated rows returns `409 Conflict`.
  - Worker claims jobs with `FOR UPDATE SKIP LOCKED` inside an atomic transaction setting `status = 'running'`, `locked_at = NOW()`, `locked_by = worker_id`, `attempts = attempts + 1`.

---

## 5. Files/Modules Expected to Be Created or Modified

- `backend/alembic.ini`
- `backend/migrations/env.py` and `backend/migrations/versions/0001_*.py` .. `0005_*.py`
- `backend/app/db/base.py`, `backend/app/db/session.py`
- `backend/app/db/models/*.py` (one module per domain group: `identity.py`, `ideas.py`, `research.py`, `content.py`, `media.py`, `publishing.py`, `analytics.py`, `jobs.py`)
- `backend/app/db/repositories/*.py`

---

## 6. API and Database Dependencies

- Requires PostgreSQL 16+ (local Docker `pgvector/pgvector:pg16` and Supabase PostgreSQL in prod).
- All backend services (`03-backend-implementation.md`) depend on these SQLAlchemy models and Alembic migrations.

---

## 7. Security Considerations

- **Encrypted Secrets**: `publishing_destinations.encrypted_credentials` stores ciphertext only; never expose in API DTOs or logs.
- **No Direct Client DB Access**: Even if hosted on Supabase, disable/restrict public PostgREST access via RLS `DENY ALL` policies for `anon`/`authenticated` roles when all access routes through FastAPI service role.
- **SQL Injection Prevention**: Use SQLAlchemy parameterized queries exclusively; validate any dynamic sort column against an allowlist.

---

## 8. Testing Requirements

- **Migration Tests**: Run `alembic upgrade head` -> `alembic downgrade base` -> `alembic upgrade head` cleanly on a disposable PostgreSQL container in CI.
- **Constraint & Lifecycle Tests**:
  - Verify editing an approved variant clears `approved_version_id`, sets `status='review'`, and writes an `approval_events` row.
  - Verify `publish_jobs` rejects duplicate active jobs for the same `(variant_id, version_id, destination_id, action)`.
  - Verify `FOR UPDATE SKIP LOCKED` across two concurrent worker transactions claims distinct jobs without double execution.

---

## 9. Acceptance Criteria

- [ ] All 21 tables (19 documented + `approval_events` + `variant_media_assets`) are modeled in SQLAlchemy and Alembic migrations.
- [ ] Every foreign key, `CHECK` constraint, unique constraint, and query index is present.
- [ ] Approved-version integrity and version immutability are enforced at both service and DB constraint levels.
- [ ] `alembic upgrade head` succeeds on a clean PostgreSQL+pgvector database without manual SQL edits.

---

## 10. Implementation Dependencies

- **Depends on**: `01-final-architecture.md`.
- **Blocks**: `03-backend-implementation.md`, `05-ai-content-engine.md`, `06-research-engine.md`, `07-media-and-visual-generation.md`, `08-publishing-integrations.md`.

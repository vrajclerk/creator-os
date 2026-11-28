# Database Design

## 1. Database choice

Use PostgreSQL. Supabase can host the initial database and provide authentication, but the backend remains responsible for domain authorization and business rules.

Enable `pgvector` when semantic retrieval is implemented.

## 2. Core entities

| Table | Purpose |
|---|---|
| users | Owner/account |
| writing_profiles | Editorial identity and preferences |
| writing_samples | Approved examples |
| ideas | Raw input |
| content_projects | One idea/research project |
| research_runs | Research execution |
| research_sources | Source metadata and extracted content |
| verified_claims | Factual claims and verification status |
| claim_sources | Many-to-many claim/source relation |
| content_variants | LinkedIn/portfolio/external outputs |
| content_versions | Immutable content versions |
| prompt_templates | Versioned generation instructions |
| media_assets | Original and derived media metadata |
| publishing_destinations | Connected platform accounts |
| publish_jobs | Durable scheduled/publishing jobs |
| publication_records | External IDs and URLs |
| analytics_snapshots | Time-series performance |
| content_feedback | Human feedback and ratings |
| automation_runs | Job execution and operational audit |

## 3. Relationships

```mermaid
erDiagram
  USERS ||--|| WRITING_PROFILES : owns
  USERS ||--o{ IDEAS : creates
  USERS ||--o{ WRITING_SAMPLES : approves
  IDEAS ||--o{ CONTENT_PROJECTS : starts
  CONTENT_PROJECTS ||--o{ RESEARCH_RUNS : has
  RESEARCH_RUNS ||--o{ RESEARCH_SOURCES : collects
  RESEARCH_RUNS ||--o{ VERIFIED_CLAIMS : extracts
  VERIFIED_CLAIMS ||--o{ CLAIM_SOURCES : supported_by
  RESEARCH_SOURCES ||--o{ CLAIM_SOURCES : supports
  CONTENT_PROJECTS ||--o{ CONTENT_VARIANTS : generates
  CONTENT_VARIANTS ||--o{ CONTENT_VERSIONS : versions
  CONTENT_VARIANTS ||--o{ MEDIA_ASSETS : uses
  CONTENT_VARIANTS ||--o{ PUBLISH_JOBS : schedules
  PUBLISHING_DESTINATIONS ||--o{ PUBLISH_JOBS : receives
  PUBLISH_JOBS ||--o| PUBLICATION_RECORDS : creates
  PUBLICATION_RECORDS ||--o{ ANALYTICS_SNAPSHOTS : measures
```

## 4. Suggested schema

The following is a starting point. The implementation must add foreign keys, indexes, constraints, timestamps, and migrations.

```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE ideas (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL,
    input_type TEXT NOT NULL CHECK (input_type IN ('idea','url','notes','trend','existing_content')),
    raw_input TEXT NOT NULL,
    title TEXT,
    status TEXT NOT NULL DEFAULT 'inbox',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE content_projects (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL,
    idea_id UUID REFERENCES ideas(id),
    title TEXT NOT NULL,
    topic TEXT NOT NULL,
    master_brief JSONB,
    status TEXT NOT NULL DEFAULT 'research_pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE research_runs (
    id UUID PRIMARY KEY,
    project_id UUID NOT NULL REFERENCES content_projects(id),
    status TEXT NOT NULL DEFAULT 'pending',
    query TEXT,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    error_message TEXT
);

CREATE TABLE research_sources (
    id UUID PRIMARY KEY,
    research_run_id UUID NOT NULL REFERENCES research_runs(id),
    url TEXT NOT NULL,
    normalized_url TEXT,
    title TEXT,
    publisher TEXT,
    published_at TIMESTAMPTZ,
    retrieved_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    extracted_content TEXT,
    reliability_category TEXT,
    content_hash TEXT
);

CREATE TABLE verified_claims (
    id UUID PRIMARY KEY,
    research_run_id UUID NOT NULL REFERENCES research_runs(id),
    claim_text TEXT NOT NULL,
    classification TEXT NOT NULL CHECK (
      classification IN ('verified','partially_verified','opinion','personal_experience','unverified')
    ),
    confidence NUMERIC(5,2),
    notes TEXT
);

CREATE TABLE claim_sources (
    claim_id UUID NOT NULL REFERENCES verified_claims(id),
    source_id UUID NOT NULL REFERENCES research_sources(id),
    support_type TEXT,
    PRIMARY KEY (claim_id, source_id)
);

CREATE TABLE content_variants (
    id UUID PRIMARY KEY,
    project_id UUID NOT NULL REFERENCES content_projects(id),
    platform TEXT NOT NULL,
    content_type TEXT NOT NULL,
    title TEXT,
    body_markdown TEXT,
    metadata JSONB NOT NULL DEFAULT '{}',
    status TEXT NOT NULL DEFAULT 'draft',
    current_version INTEGER NOT NULL DEFAULT 1,
    quality_score NUMERIC(5,2),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE content_versions (
    id UUID PRIMARY KEY,
    variant_id UUID NOT NULL REFERENCES content_variants(id),
    version_number INTEGER NOT NULL,
    title TEXT,
    body_markdown TEXT,
    metadata JSONB NOT NULL DEFAULT '{}',
    change_reason TEXT,
    created_by TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (variant_id, version_number)
);

CREATE TABLE media_assets (
    id UUID PRIMARY KEY,
    project_id UUID NOT NULL REFERENCES content_projects(id),
    variant_id UUID REFERENCES content_variants(id),
    asset_type TEXT NOT NULL,
    storage_key TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    width INTEGER,
    height INTEGER,
    file_size_bytes BIGINT,
    alt_text TEXT,
    metadata JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE publishing_destinations (
    id UUID PRIMARY KEY,
    user_id UUID NOT NULL,
    provider TEXT NOT NULL,
    display_name TEXT NOT NULL,
    external_account_id TEXT,
    credential_reference TEXT,
    capabilities JSONB NOT NULL DEFAULT '{}',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE publish_jobs (
    id UUID PRIMARY KEY,
    variant_id UUID NOT NULL REFERENCES content_variants(id),
    version_id UUID REFERENCES content_versions(id),
    destination_id UUID NOT NULL REFERENCES publishing_destinations(id),
    scheduled_at TIMESTAMPTZ,
    status TEXT NOT NULL DEFAULT 'queued',
    idempotency_key TEXT NOT NULL UNIQUE,
    retry_count INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE publication_records (
    id UUID PRIMARY KEY,
    publish_job_id UUID NOT NULL UNIQUE REFERENCES publish_jobs(id),
    provider TEXT NOT NULL,
    external_post_id TEXT,
    published_url TEXT,
    published_at TIMESTAMPTZ,
    response_metadata JSONB NOT NULL DEFAULT '{}'
);

CREATE TABLE analytics_snapshots (
    id UUID PRIMARY KEY,
    publication_id UUID NOT NULL REFERENCES publication_records(id),
    captured_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    metrics JSONB NOT NULL DEFAULT '{}'
);
```

## 5. Additional schema requirements

- Add `writing_profiles` and `writing_samples`.
- Add `prompt_templates` with immutable version numbers.
- Add `content_feedback`.
- Add `automation_runs` or a generalized `jobs` table.
- Add `approved_at`, `approved_by`, and `approval_version_id` or an approval audit table.
- Add a unique constraint for provider + external account ID where appropriate.
- Add indexes for project ID, status, created_at, scheduled_at, and destination.
- Store token secrets in a secret manager or encrypted credential store. `credential_reference` must not contain a plaintext token.
- Add RLS if direct Supabase client access is used. Prefer backend-only database access for privileged operations.

## 6. Content lifecycle constraints

- A variant must not be published unless its approved version is the version being published.
- Editing after approval invalidates the previous approval.
- A publication record references the exact content version sent.
- Published versions are immutable.
- A retry must not create a second publication if the first request succeeded but its response was lost.

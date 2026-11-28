# CreatorOS Implementation Task Breakdown (`TASKS.md`)

> **Status**: Phase 0 hygiene & Phase 1 core foundation implemented (offline tests & build passing). `P0-03` (GitHub portfolio inspection), `P0-04` (live API verification), and live PostgreSQL migration execution await target URLs/credentials.  
> **Complexity Scale**: `S` (Small: < 0.5 day), `M` (Medium: 0.5–1.5 days), `L` (Large: 2–3 days).  
> **Priority Scale**: `P0` (Critical Path / Blocker), `P1` (Core MVP), `P2` (Important / Post-Core), `P3` (Nice-to-Have / Conditional).

---

## Phase 0: Repository Discovery, Decisions & Hygiene

| Task ID | Description | Priority | Dependencies | Expected Files | Acceptance Criteria | Complexity |
|---|---|---|---|---|---|---|
| `P0-01` | Initialize Git repository, `.gitignore`, and `.env.example` (names only, no real secrets). | P0 | None | `.gitignore`, `.env.example` | `git status` clean; sensitive patterns ignored; all documented env vars listed. | S |
| `P0-02` | Create `docker-compose.yml` for local PostgreSQL 16 + `pgvector` and optional MinIO profile. | P0 | `P0-01` | `docker-compose.yml` | `docker compose up -d db` starts healthy `pgvector` Postgres instance. | S |
| `P0-03` | Inspect external Portfolio / Payload CMS repo (version, collections, auth, Lexical node schema) and document contract. | P0 | None | `implementation-plans/creatoros/payload-contract-notes.md` (or ADR) | Verified Payload API schema, auth method, and Lexical AST node list documented. | M |
| `P0-04` | Verify live external API docs & account entitlements (Gemini model IDs & embedding dims, DEV.to schema, Buffer GraphQL limits, Hashnode Pro status). | P1 | None | ADR / notes in `docs/` or `implementation-plans/` | Exact API endpoints, rate limits, and capability flags verified from official docs. | M |
| `P0-05` | Set up GitHub Actions CI skeleton (backend lint/test + frontend typecheck/build jobs). | P1 | `P0-01` | `.github/workflows/ci.yml` | CI workflow parses cleanly and runs on push/PR once `backend/` & `frontend/` exist. | S |

---

## Phase 1: Core Foundation, Research & Master Brief

| Task ID | Description | Priority | Dependencies | Expected Files | Acceptance Criteria | Complexity |
|---|---|---|---|---|---|---|
| `P1-01` | Bootstrap `backend/` Python 3.13 project (`pyproject.toml`, `ruff`, `mypy`, `pytest`), `core/config.py`, `core/logging.py`, `core/errors.py`. | P0 | `P0-01` | `backend/pyproject.toml`, `backend/app/core/*`, `backend/app/main.py` | FastAPI boots; `/healthz` returns `200`; `ruff` and `mypy` pass; secrets redacted in logs. | M |
| `P1-02` | Configure async SQLAlchemy 2.x session factory and Alembic migrations (`0001`–`0004` core tables + constraints + indexes). | P0 | `P0-02`, `P1-01` | `backend/alembic.ini`, `backend/migrations/*`, `backend/app/db/*` | `alembic upgrade head` & `downgrade base` pass on clean PostgreSQL+pgvector container. | L |
| `P1-03` | Implement owner authentication (`auth` router, password hashing, JWT issue/verify, optional Supabase JWT verification, Fernet credential vault). | P0 | `P1-02` | `backend/app/core/security.py`, `backend/app/api/v1/routers/auth.py` | `/auth/login`, `/auth/me` work; protected endpoints return `401` without valid JWT. | M |
| `P1-04` | Implement durable PostgreSQL `jobs` dispatcher, `FOR UPDATE SKIP LOCKED` worker runner, error classifier, and stale-lease reaper. | P0 | `P1-02` | `backend/app/jobs/{dispatcher.py,handlers.py,worker.py}`, `backend/app/api/v1/routers/jobs.py` | Worker claims jobs concurrently without overlap; transient errors retry with backoff; stale leases recover. | L |
| `P1-05` | Implement `Ideas` and `ContentProjects` modules (CRUD, `input_hash` duplicate warning, idea-to-project conversion, `/dashboard` summary). | P0 | `P1-03` | `backend/app/modules/{ideas,projects}/*`, `backend/app/api/v1/routers/{ideas,projects,dashboard}.py` | Submit all 5 input types, warn on duplicate hash, convert idea to project atomically. | M |
| `P1-06` | Implement `LLMProvider` abstraction + `GeminiProvider`, `OpenAICompatibleProvider`, `OllamaProvider`, and `MockLLMProvider`. | P0 | `P1-01` | `backend/app/ai/providers/*` | Structured JSON & text generation work with token/latency metadata; contract tests pass via `respx`. | M |
| `P1-07` | Implement SSRF-hardened `SafeHTTPFetcher`, URL normalizer, content extractor (`trafilatura`), `SearchProvider` (`NoOp`/RSS/DuckDuckGo/Tavily), and source cache. | P0 | `P1-01` | `backend/app/integrations/research/*` | Blocks localhost, RFC1918, metadata IPs, non-HTTP schemes, and malicious 302 redirects in unit tests. | M |
| `P1-08` | Implement `ResearchService` (`research_project` job): source collection, atomic claim extraction, `claim_sources` linking, classification, and `PATCH /claims/{id}` review. | P0 | `P1-04`, `P1-06`, `P1-07` | `backend/app/modules/research/*`, `backend/app/api/v1/routers/research.py` | Research job saves sources & linked claims; hallucinated `source_id` rejected; unverified claims flagged. | L |
| `P1-09` | Implement `BriefService` (`generate_master_brief` job & `PATCH /projects/{id}/brief` editing) enforcing `personal_experience` non-fabrication guardrail. | P0 | `P1-08` | `backend/app/ai/schemas/brief.py`, `backend/app/modules/projects/brief_service.py` | Master brief conforms to schema; `personal_experience.details` stays `null` if not provided by user. | M |
| `P1-10` | Scaffold `frontend/` (React, Vite, TypeScript, Tailwind, TanStack Query, RHF+Zod, Router) + AppShell + Auth login + Dashboard + Idea Inbox + Research/Brief pages. | P0 | `P1-03`, `P1-05`, `P1-09` | `frontend/package.json`, `frontend/src/app/*`, `frontend/src/features/{dashboard,ideas,research}/*` | User logs in, submits idea, converts to project, triggers research polling, inspects claims, and edits Master Brief. | L |

---

## Phase 2: Three Content Engines, Versioning & Approval Gate

| Task ID | Description | Priority | Dependencies | Expected Files | Acceptance Criteria | Complexity |
|---|---|---|---|---|---|---|
| `P2-01` | Implement `prompt_templates` loader, DB seeder CLI, and initial versioned prompt YAML seeds (`v1`). | P0 | `P1-02`, `P1-06` | `backend/app/ai/prompts/{loader.py,seeds/*.yaml}` | Active prompts load from DB; `content_versions` records exact `prompt_template_id`. | S |
| `P2-02` | Implement `LinkedInEngine`, `PortfolioEngine`, `ExternalEngine`, and `AIOrchestrator` (`generate_*_variant` jobs). | P0 | `P1-09`, `P2-01` | `backend/app/ai/schemas/{linkedin,portfolio,external}.py`, `backend/app/ai/orchestrator.py` | One Master Brief generates 3 distinct, schema-valid platform-native variants asynchronously. | L |
| `P2-03` | Implement `VersionService` (immutable `content_versions`, optimistic lock `expected_version`, restore version) and `regenerate_section` handler. | P0 | `P2-02` | `backend/app/modules/content/{version_service.py,section_editor.py}` | Editing creates version `N+1`; stale `expected_version` returns `409`; section regen leaves other sections/variants untouched. | M |
| `P2-04` | Implement two-stage `QualityService` (deterministic checks: Markdown parse, lengths, tags, buzzwords, unverified claims, `content_hash` + model-based advisory score). | P0 | `P2-02` | `backend/app/modules/content/quality_service.py`, `backend/app/ai/schemas/quality.py` | Deterministic checks flag missing sources, >4 DEV.to tags, buzzwords, and exact duplicates. | M |
| `P2-05` | Implement `ApprovalService` (`approve`, `request-changes`, `approval_events` audit, automatic invalidation on edit). | P0 | `P2-03`, `P2-04` | `backend/app/modules/content/approval_service.py`, `backend/app/api/v1/routers/variants.py` | Approval binds to `approved_version_id`; editing an approved variant clears approval and sets `review`. | M |
| `P2-06` | Build Content Studio UI (LinkedIn, Portfolio, External tabs), Markdown editor + sanitized preview, autosave with `409` conflict modal, version history, and Approval Gate UI. | P0 | `P1-10`, `P2-05` | `frontend/src/components/{editor,preview,feedback}/*`, `frontend/src/features/content-studio/*` | All 3 tabs edit independently with autosave, version restore, claim panel, and warning-aware approval. | L |

---

## Phase 3: Media Storage, Visuals & Carousel Builder

| Task ID | Description | Priority | Dependencies | Expected Files | Acceptance Criteria | Complexity |
|---|---|---|---|---|---|---|
| `P3-01` | Implement `ObjectStorageProvider` (`S3StorageProvider` for R2/MinIO + `LocalDiskStorageProvider`) with immutable key conventions. | P1 | `P1-01` | `backend/app/integrations/storage/{base.py,s3_r2.py,local.py}` | Presigned PUT/GET URLs and byte read/write work in both local disk and S3/MinIO modes. | M |
| `P3-02` | Implement `MediaService` (upload presign/complete, magic-byte + SVG sanitization + dimension/checksum extraction, `variant_media_assets` attach/detach). | P1 | `P1-02`, `P3-01` | `backend/app/modules/media/{service.py,validator.py,processor.py}`, `backend/app/api/v1/routers/media.py` | Spoofed MIME types and unsafe SVGs rejected (`422`); one asset attaches to multiple variants; originals never overwritten. | M |
| `P3-03` | Implement template-based HTML/SVG diagram & slide renderer + multi-page Carousel PDF exporter (`export_carousel_pdf` job) + AI image prompt brief. | P1 | `P3-02` | `backend/app/modules/media/{carousel_renderer.py,templates/*.html}` | 5–8 slide carousel exports to ordered PNG slide assets + 1 valid PDF in R2. | L |
| `P3-04` | Build Media Library page, presigned uploader, aspect-ratio/crop previewer, and LinkedIn Carousel slide editor (edit copy, reorder slides, regen slide, export PDF). | P1 | `P2-06`, `P3-03` | `frontend/src/components/media/*`, `frontend/src/features/{media-library,content-studio}/*` | User uploads images, attaches featured image, reorders carousel slides, and downloads exported PDF. | L |

---

## Phase 4: Personalization, Content Library & Duplicate Detection

| Task ID | Description | Priority | Dependencies | Expected Files | Acceptance Criteria | Complexity |
|---|---|---|---|---|---|---|
| `P4-01` | Create Alembic migration `0005_pgvector_indexes` and implement embedding generation pipeline (`embed_text`) for `writing_samples` and `content_variants`. | P1 | `P1-06`, `P2-02` | `backend/migrations/versions/0005_*.py`, `backend/app/modules/writing_profile/embeddings.py` | Embeddings persist in `pgvector` columns and cosine similarity queries return ranked matches. | M |
| `P4-02` | Implement `WritingProfileService` (profile CRUD, approved `writing_samples` CRUD, top-K sample injection into prompts, `content_feedback` + owner-approved profile proposals). | P1 | `P4-01` | `backend/app/modules/writing_profile/*`, `backend/app/api/v1/routers/writing_profile.py` | Generation prompts retrieve 3–5 platform-matched samples; feedback proposals require explicit owner apply. | M |
| `P4-03` | Implement Content Library search (`GET /variants`) and semantic + exact duplicate checker (`POST /variants/check-duplicates`). | P1 | `P4-01` | `backend/app/modules/content/search_service.py` | Search filters by platform/status/topic; near-duplicate drafts (>0.85 similarity) trigger warnings. | M |
| `P4-04` | Build Writing Profile / Samples manager UI and Content Library page with duplicate indicators and prompt-version comparison. | P1 | `P4-02`, `P4-03` | `frontend/src/features/{writing-profile,content-library}/*` | Owner manages persona, approves samples, reviews proposed profile updates, and searches past content. | M |

---

## Phase 5: Publishing Adapters & Idempotent Dispatch

| Task ID | Description | Priority | Dependencies | Expected Files | Acceptance Criteria | Complexity |
|---|---|---|---|---|---|---|
| `P5-01` | Implement `PublishingProvider` protocol, `PublishingService`, encrypted `publishing_destinations` CRUD, `Idempotency-Key` + `payload_hash`, and `publish_variant` worker handler with remote reconciliation. | P0 | `P1-04`, `P2-05` | `backend/app/modules/publishing/{service.py,reconciler.py}`, `backend/app/api/v1/routers/publishing.py` | Unapproved variants rejected; duplicate idempotency keys deduplicated; timeout checks remote state before retry. | L |
| `P5-02` | Implement `ManualExportAdapter` (Markdown, sanitized HTML, Medium import checklist, LinkedIn bundle) and `GET /variants/{id}/export`. | P0 | `P5-01` | `backend/app/integrations/social/manual_export.py` | Works for any approved variant with zero external API keys configured. | S |
| `P5-03` | Implement `DevToAdapter` (Forem API draft creation, publish, update, `fetch_publication`, 429 `Retry-After`). | P1 | `P0-04`, `P5-01` | `backend/app/integrations/social/devto.py` | Approved DEV.to draft created and recorded in `publication_records`; contract tests pass. | M |
| `P5-04` | Implement **both** `PayloadCMSAdapter` (deterministic Markdown->Lexical AST converter, Payload media upload, draft creation) and `GitHubPRAdapter` (branch + commit + PR). | P0 | `P0-03`, `P3-02`, `P5-01` | `backend/app/integrations/cms/{lexical_converter.py,payload_cms.py,github_pr.py}` | Converts canonical Markdown to verified Lexical AST and creates Payload draft AND opens GitHub PR idempotently. | L |
| `P5-05` | Implement `BufferAdapter` (GraphQL channel sync, scheduled LinkedIn post, explicit carousel capability guard with manual fallback). | P1 | `P0-04`, `P5-01` | `backend/app/integrations/social/buffer.py` | Syncs LinkedIn channel, schedules approved post, raises `UnsupportedCapabilityError` if carousel PDF unsupported. | M |
| `P5-06` | (Conditional) Implement `HashnodeAdapter` only if `P0-04` confirms Pro entitlement and schema. | P2 | `P0-04`, `P5-01` | `backend/app/integrations/social/hashnode.py` | Creates draft/article with canonical URL; contract tests pass. | M |
| `P5-07` | Build Integrations Settings UI (connection test, capability badges), Publish/Schedule modal, and Publishing Calendar view. | P1 | `P5-01`..`P5-05` | `frontend/src/features/{integrations,calendar}/*` | Owner connects destinations, sees explicit capability flags, triggers draft/schedule, and tracks status on calendar. | M |

---

## Phase 6: Analytics, Weekly Reports & Automation

| Task ID | Description | Priority | Dependencies | Expected Files | Acceptance Criteria | Complexity |
|---|---|---|---|---|---|---|
| `P6-01` | Implement `AnalyticsService` (`analytics_snapshots` normalization, `sync_publication_metrics` worker job, manual metrics entry endpoint). | P2 | `P5-01` | `backend/app/modules/analytics/*`, `backend/app/api/v1/routers/analytics.py` | Pulls metrics from capability-enabled adapters (Buffer/DEV.to); supports manual snapshot entry for LinkedIn/Medium. | M |
| `P6-02` | Implement scheduled `generate_weekly_report` job (performance summary + AI token cost summary + topic/format recommendations) and failure notifications. | P2 | `P1-04`, `P6-01` | `backend/app/jobs/scheduler.py`, `backend/app/modules/analytics/reports.py` | Weekly report summarizes published output, top formats, failed jobs, and token usage. | M |
| `P6-03` | Implement lightweight RSS/feed trend discovery (`discover_trends`) feeding Idea Inbox suggestions (and optional daily.dev feed if verified). | P3 | `P1-07`, `P1-05` | `backend/app/integrations/research/rss.py`, `backend/app/modules/ideas/discovery.py` | Curated developer RSS feeds surface candidate topics in Idea Inbox without scraping spam. | M |
| `P6-04` | Build Analytics dashboard (charts by topic/format/destination, manual metrics form, weekly recommendations) and Playwright golden-path E2E suite. | P2 | `P6-01`, `P6-02` | `frontend/src/features/analytics/*`, `frontend/e2e/golden-path.spec.ts` | Analytics view renders metrics & recommendations; E2E golden path passes in CI. | M |

# 11 - Implementation Sequence & Decisions Requiring Approval

## 1. Objective

Sequence the CreatorOS build into realistic, dependency-ordered phases tailored to the greenfield state of `D:\AI Content Generator`, recalibrating the roadmap in `creatoros-implementation-docs/planning/implementation-roadmap.md` and highlighting unresolved decisions, external API verifications, and potential blockers prior to Phase 1 coding.

---

## 2. Existing Implementation Analysis

- `creatoros-implementation-docs/planning/implementation-roadmap.md` estimates **8-12 weeks** across Phases 0–6 for a solo developer.
- **Recalibration After Inspection**:
  - Because `D:\AI Content Generator` has **no existing code** (no boilerplate, auth, DB, or UI), Phase 1 takes a full 2 weeks to stand up both the FastAPI modular monolith + Alembic + Worker AND the React/Vite shell cleanly.
  - Because the **Portfolio / Payload CMS repository is absent from this workspace**, Payload CMS discovery in Phase 0 is a critical path item that does **not** block Phases 1–4, but **does** gate Phase 5's `PayloadCMSAdapter`.

---

## 3. Required Changes

Follow strict dependency ordering so foundational invariants (migrations, auth, durable jobs, Markdown versioning, approval gate) exist before media automation, personalization, publishing adapters, or analytics.

---

## 4. Proposed Implementation Sequence

### Phase 0: Repository Discovery, Decisions & Hygiene (Days 1–3)
- Initialize Git repo, `.gitignore`, `.env.example`, `docker-compose.yml` (`pgvector/pgvector:pg16`), and CI skeleton.
- Resolve open owner decisions (§7/§8 below) and inspect external Portfolio / Payload CMS repo (if available).
- Verify free-tier quotas and live API docs for Gemini API, DEV.to Forem API, Buffer GraphQL API, and optional Hashnode/daily.dev.
- **Exit Gate**: Verified technical baseline, repo bootstrapped, zero blockers for Phase 1.

### Phase 1: Core Foundation, Research & Master Brief (Weeks 1–2)
- Scaffold `backend/` (FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic migrations `0001`–`0003` core tables, owner Auth, structured logging, error taxonomy).
- Implement `jobs` durable worker (`SKIP LOCKED` + `LeaseReaper`) and `LLMProvider` (`GeminiProvider`, `MockLLMProvider`).
- Implement `ideas`, `content_projects`, `research` (SSRF-safe URL fetcher, caching, claim extraction/linking), and `MasterBrief` generation.
- Scaffold `frontend/` (React + Vite + Tailwind + TanStack Query + Auth + Dashboard, Idea Inbox, Research & Master Brief view).
- **Exit Gate**: Submit an idea or URL -> run durable research job -> inspect verified/unverified claims -> generate and edit Master Brief.

### Phase 2: Three Content Engines, Versioning & Approval Gate (Weeks 3–4)
- Seed versioned `prompt_templates` and implement `AIOrchestrator` + `LinkedInEngine`, `PortfolioEngine`, `ExternalEngine`, and section-level regeneration.
- Implement `VersionService` (immutable `content_versions`, optimistic locking `expected_version`), deterministic + advisory `QualityService`, and `ApprovalService` (`approval_events`, approval invalidation on edit).
- Build Content Studio 3-tab UI (LinkedIn, Portfolio, External), Markdown editor + sanitized preview, Version History viewer, and Approval Gate modal.
- **Exit Gate**: One Master Brief generates three independently editable, versioned variants with quality warnings and enforced approval state machine.

### Phase 3: Media Storage, Visuals & Carousel Builder (Weeks 5–6)
- Implement `ObjectStorageProvider` (`S3StorageProvider` for R2/MinIO + `LocalDiskStorageProvider`) and upload presign + magic-byte/size/SVG sanitization validation.
- Implement `media_assets` + `variant_media_assets` reuse, Pillow derived sizing, HTML/SVG slide & diagram templates, and multi-page Carousel PDF export.
- Build Media Library UI, aspect-ratio previewer, and LinkedIn Carousel slide editor (edit, reorder, regenerate slide, export PDF).
- **Exit Gate**: Upload/generate media, attach across variants without overwriting originals, and build/reorder/export a multi-page LinkedIn carousel PDF.

### Phase 4: Personalization, Content Library & Duplicate Detection (Weeks 7–8)
- Enable `pgvector` HNSW indexes (`0005` migration) and `embed_text()` pipeline.
- Implement `WritingProfileService` (structured editorial persona, approved `writing_samples`, top-K sample retrieval injected into generation prompts, `content_feedback` + owner-approved profile proposals).
- Build Content Library search, exact (`content_hash`) + semantic (`pgvector`) duplicate detection warnings, and prompt-version comparison view.
- **Exit Gate**: Future generation retrieves relevant approved writing samples and flags near-duplicate topics/drafts.

### Phase 5: Publishing Adapters & Idempotent Dispatch (Weeks 9–10)
- Implement `PublishingService`, `publish_jobs`, `publication_records`, credential encryption, `Idempotency-Key` + `payload_hash`, and timeout reconciliation.
- Build `ManualExportAdapter` (always works, including Medium workflow) and `DevToAdapter` (draft/publish).
- Build `BufferAdapter` (LinkedIn scheduling, subject to verified GraphQL capabilities) and `PayloadCMSAdapter` (Markdown -> Lexical, gated on Phase 0 Payload repo inspection) and/or `GitHubPRAdapter`.
- Optionally add `HashnodeAdapter` only if Pro plan entitlement is confirmed.
- Build Integrations Settings UI (with connection test), Publishing modal, and Publishing Calendar view.
- **Exit Gate**: Approved variants safely dispatch as drafts/scheduled posts with idempotent retries; unapproved variants are rejected.

### Phase 6: Analytics, Weekly Reports & Automation (Weeks 11–12)
- Implement `AnalyticsService` (`analytics_snapshots` normalization, scheduled `sync_publication_metrics` worker job for supported adapters, manual metrics entry for unsupported platforms like LinkedIn/Medium).
- Implement scheduled `generate_weekly_report` job, basic RSS/feed trend discovery (`discover_trends`), performance-informed topic/format recommendations, and failure notifications.
- Build Analytics dashboard and Trends inbox integration.
- **Exit Gate**: Dashboard displays historical performance across destinations, manual + synced snapshots, and weekly recommendations.

---

## 5. Files/Modules Expected to Be Created or Modified

- This sequence governs all directories defined in `01-final-architecture.md` through `10-testing-and-quality-assurance.md`.
- Detailed task-by-task tracking lives in `implementation-plans/creatoros/TASKS.md`.

---

## 6. API and Database Dependencies

- Strict dependency chain enforced across phases:
  - No platform publishing (Phase 5) before content versioning & approval (Phase 2).
  - No writing-style retrieval (Phase 4) before `content_variants` & `writing_samples` exist (Phase 2).
  - No carousel PDF automation (Phase 3) before `ObjectStorageProvider` & `media_assets` exist (Phase 3 start).
  - No analytics recommendations (Phase 6) before `publication_records` & `analytics_snapshots` exist (Phase 5/6).

---

## 7. Security & Blocker Analysis

### 7.1 Approved Technical Decisions (Locked)

1. **External Portfolio / Payload CMS**: Portfolio codebase lives on the owner's GitHub and Phase 5 will target **both** `PayloadCMSAdapter` (Payload API + Markdown-to-Lexical) and `GitHubPRAdapter` (branch + PR). Exact GitHub repo URL/token to be supplied before `P0-03` / Phase 5.
2. **Authentication Strategy**: **Supabase Auth JWT verification** (`AUTH_MODE=supabase_jwt`, verifying Supabase JWKS/JWT secret in FastAPI `AuthDependency`, with deterministic test JWT verification in `pytest`).
3. **Research Web Search Default**: **Recommended free/no-key default** — direct URL ingestion + RSS feeds + `DuckDuckGoSearchAdapter`, with optional Tavily/Brave pluggable behind `SearchProvider`.
4. **Carousel PDF Renderer**: **Recommended Playwright headless Chromium** inside the worker container behind `SlideRenderer` protocol for identical 1080x1350 PNG slides and multi-page PDF exports from HTML/CSS/SVG templates.
5. **Staging/Production Hosting**: Owner confirmed hosting targets are ready; exact container host provider and domain names will be wired during deployment configuration.

### 7.2 External API Capabilities Requiring Live Verification Before Coding

| External API | Specific Items to Verify Against Current Docs | Impacted Phase |
|---|---|---|
| **Payload CMS (Owner's Portfolio)** | Payload version, `/api/posts` & `/api/media` schemas, API key vs. JWT auth, Lexical editor plugins/node structure. | Phase 0 / Phase 5 |
| **Buffer GraphQL (`api.buffer.com`)** | Current free-tier channel/post limits, exact LinkedIn post & document/carousel PDF mutation support, metrics fields available. | Phase 0 / Phase 5 |
| **DEV.to / Forem REST API** | Current `POST /api/articles` / `PUT /api/articles/{id}` payload fields, max tags, rate limits, `main_image` URL requirements. | Phase 0 / Phase 5 |
| **Hashnode GraphQL API** | Confirm whether current publication has required Pro entitlement for API reads/mutations. | Phase 0 / Phase 5 (Optional) |
| **daily.dev Public API** | Confirm feed/discovery endpoints vs. Squad publishing eligibility. | Phase 0 / Phase 6 (Optional) |
| **Gemini API (`google-genai`)** | Confirm current free/low-cost model IDs, structured JSON schema limits, and embedding model dimensions (`768` vs `1536`/`3072`). | Phase 0 / Phase 1 |

---

## 8. Testing Requirements

- Each phase concludes only when its automated unit/contract/integration/UI checks pass cleanly in CI (`10-testing-and-quality-assurance.md`).

---

## 9. Acceptance Criteria

- [ ] Phase 0–6 dependencies are strictly acyclic and ordered.
- [ ] All unresolved decisions and external API verification gates are explicitly surfaced to the owner before Phase 1 starts.
- [ ] Plan avoids unnecessary paid services (supports free local Postgres, local disk/MinIO dev storage, URL/RSS research without paid search APIs, manual Medium export, and template-based carousel rendering).

---

## 10. Implementation Dependencies

- **Depends on**: All prior planning documents (`00` through `10`).
- **Blocks**: Start of Phase 0 / Phase 1 development pending user approval.

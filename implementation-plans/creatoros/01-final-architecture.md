# 01 - Final Implementation Architecture

## 1. Objective

Define the target modular monolith architecture for CreatorOS tailored to the greenfield `D:\AI Content Generator` repository while preserving every architectural principle in `creatoros-implementation-docs/`: FastAPI modular monolith, React/Vite frontend, PostgreSQL system of record, provider-based AI and publishing adapters, Markdown as canonical content, DB-backed durable jobs, and mandatory human approval before publishing.

---

## 2. Existing Implementation Analysis

- As documented in `00-repository-assessment.md`, `D:\AI Content Generator` currently contains only `creatoros-implementation-docs/` and no existing frontend, backend, database, or Payload CMS code.
- Because the codebase is greenfield, there are **no legacy code conflicts** to refactor around. However, we must preserve clean integration boundaries for the **external Portfolio website (reportedly Payload CMS + Lexical)** and external distribution APIs (Buffer, DEV.to, GitHub, optional Hashnode).

---

## 3. Required Changes

Create a clean, single-repository monorepo layout containing:

1. `backend/` — FastAPI modular monolith API server + shared worker runtime + Alembic migrations + pytest suite.
2. `frontend/` — React + Vite + TypeScript editorial dashboard + Vitest/Playwright tests.
3. `infra/` — Local Docker Compose (`postgres` with `pgvector`, optional `minio` for S3-compatible R2 emulation), deployment configs, and backup scripts.
4. `creatoros-implementation-docs/` — Preserved untouched as reference docs (plus `implementation-plans/creatoros/` for execution tracking).

### Key Architectural Trade-Off Decisions

| Decision | Trade-Off Analysis | Final Recommendation |
|---|---|---|
| **Monorepo vs. Multi-repo** | Separate repos split API contract changes and slow solo development. A single repo lets backend + frontend + infra evolve atomically while keeping Payload CMS external. | Single monorepo (`backend/`, `frontend/`, `infra/`). |
| **PostgreSQL Jobs vs. Redis/Celery** | Redis/Celery adds another stateful service to host, monitor, and pay for, whereas solo personal-use throughput is low (tens of jobs/day). | PostgreSQL `jobs` table using `SELECT ... FOR UPDATE SKIP LOCKED` + separate Python worker process sharing `backend/app/`. |
| **FastAPI Auth vs. Direct Supabase Client** | Using Supabase JS SDK directly from React bypasses FastAPI business rules (approval invalidation, state machine checks, audit logging). | **Locked Decision**: All client requests go through FastAPI (`/api/v1`) using **Supabase Auth JWT verification** (`AUTH_MODE=supabase_jwt`, supporting JWKS/HS256 verification and an offline test JWT issuer in `pytest`). Do not expose direct Supabase PostgREST writes to the browser. |
| **Markdown Canonical vs. Lexical AST** | Storing Lexical JSON in DB couples CreatorOS to a specific Payload version and makes AI editing/diffing/DEV.to export fragile. | Store canonical Markdown in `content_variants` / `content_versions`. Convert Markdown -> Lexical inside `PayloadCMSAdapter` during publishing. |
| **Cloudflare R2 vs. Local Disk** | Hosting containers use ephemeral disks; local disk breaks across deploys/workers. | `ObjectStorageProvider` abstraction: `S3StorageProvider` (Cloudflare R2 in staging/prod, MinIO or local filesystem adapter in dev/CI). |

---

## 4. Proposed Implementation

### 4.1 High-Level Component Architecture

```mermaid
flowchart TB
    Owner["Owner (Browser)"]
    FE["React + Vite + TypeScript SPA<br/>(TanStack Query, RHF+Zod, Markdown Editor)"]

    subgraph BE["FastAPI Modular Monolith (backend/app)"]
        API["REST API (/api/v1)"]
        AUTH["Auth & Credential Vault"]
        IDEAS["modules/ideas"]
        RESEARCH["modules/research"]
        PROJECTS["modules/projects (Master Brief)"]
        CONTENT["modules/content (Variants, Versions, Quality, Approval)"]
        PROFILE["modules/writing_profile"]
        MEDIA["modules/media"]
        PUB["modules/publishing"]
        ANALYTICS["modules/analytics"]
        AI["ai/ (Orchestrator, Prompts, LLMProvider)"]
        ADAPTERS["integrations/ (Research, CMS, Social, Storage)"]
        JOBS["jobs/ (Dispatcher, Worker, Reaper)"]
    end

    subgraph DATA["Data & Storage"]
        PG[("PostgreSQL + pgvector")]
        R2[("Cloudflare R2 / S3")]
    end

    subgraph EXT["External Services"]
        LLM["Gemini API / OpenAI-compatible / Ollama"]
        WEB["Search API / RSS / SSRF-safe HTTP Fetch"]
        PAYLOAD["External Portfolio (Payload CMS)"]
        BUFFER["Buffer GraphQL API"]
        DEVTO["DEV.to Forem API"]
        GITHUB["GitHub REST API"]
    end

    Owner --> FE --> API
    API --> AUTH
    API --> IDEAS & RESEARCH & PROJECTS & CONTENT & PROFILE & MEDIA & PUB & ANALYTICS
    IDEAS & RESEARCH & PROJECTS & CONTENT & PROFILE & MEDIA & PUB & ANALYTICS --> PG
    RESEARCH --> ADAPTERS --> WEB
    PROJECTS & CONTENT --> AI --> LLM
    MEDIA --> ADAPTERS --> R2
    API --> JOBS --> PG
    JOBS --> RESEARCH & AI & PUB & ANALYTICS
    PUB --> ADAPTERS
    ADAPTERS --> PAYLOAD & BUFFER & DEVTO & GITHUB
```

### 4.2 Module Boundaries (Strict Dependency Rules)

1. **`api/v1/routers/`**: HTTP transport only — request validation (Pydantic), auth dependency injection, calling application services, and mapping domain exceptions to standardized JSON error envelopes. No SQL queries or LLM calls inside routers.
2. **`modules/*/`**: Domain logic organized by feature (`ideas`, `research`, `projects`, `content`, `writing_profile`, `media`, `publishing`, `analytics`). Each module owns its schemas, services, and repository methods. Cross-module calls happen through explicit Python service interfaces, not raw cross-module table mutations.
3. **`ai/`**: `LLMProvider` ABC, concrete providers (`GeminiProvider`, `OpenAICompatibleProvider`, `OllamaProvider`), prompt template loader/renderer, structured JSON schema validator, and `AIOrchestrator` (handling retries, token accounting, and model tier selection).
4. **`integrations/`**: External I/O adapters isolated behind protocols:
   - `integrations/research/`: Web search adapter, RSS adapter, SSRF-safe URL fetcher + HTML/Markdown extractor.
   - `integrations/storage/`: `ObjectStorageProvider` (R2/S3 + local dev).
   - `integrations/cms/`: `PayloadCMSAdapter` (Markdown -> Lexical converter + Payload REST/Media client), `GitHubPRAdapter`.
   - `integrations/social/`: `BufferAdapter`, `DevToAdapter`, `HashnodeAdapter` (conditional), `ManualExportAdapter` (Medium/LinkedIn fallback).
5. **`jobs/`**: Durable PostgreSQL job queue (`JobDispatcher`, `WorkerRunner`, `LeaseReaper`, `Scheduler`). Runs as a separate process (`python -m app.jobs.worker`) using the exact same domain services and database models as the API server.

### 4.3 Core Domain Invariants (Enforced in Backend Services & DB)

- **No Autonomous Publishing**: `PublishingService.create_publish_job()` and the worker's `PublishHandler` both verify `variant.status == 'approved'` and `variant.approved_version_id == publish_job.version_id`.
- **Immutable Content Versions**: Editing `content_variants` creates a new `content_versions` row (`version_number + 1`). Any edit to an `approved` variant transitions `status` back to `review`, clears `approved_version_id`, logs an `approval_events(action='invalidated')` record, and cancels queued `publish_jobs` for the old version. Published versions are never mutated.
- **Fact vs. Experience Separation**: `MasterBrief` schema separates `verified_facts` (linked to `source_ids`), `opinions`, and `personal_experience` (`provided_by_user: bool`, `details: str | null`). Prompts and post-generation validators forbid fabricating first-person claims when `provided_by_user` is false.
- **UTC Everywhere**: All DB timestamps use `TIMESTAMPTZ`; Python uses timezone-aware `datetime.now(timezone.utc)`; API serializes ISO-8601 UTC (`Z`).

---

## 5. Files/Modules Expected to Be Created or Modified

```text
d:/AI Content Generator/
├── .gitignore
├── .env.example
├── docker-compose.yml
├── creatoros-implementation-docs/          # Existing reference docs (read-only)
├── implementation-plans/creatoros/         # Planning deliverables
├── infra/
│   ├── scripts/                            # DB backup/restore & local seed scripts
│   └── github/workflows/ci.yml             # Lint, typecheck, unit/integration tests
├── backend/
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── migrations/
│   └── app/
│       ├── main.py
│       ├── api/v1/routers/
│       ├── core/                           # config, security, logging, errors, middleware
│       ├── db/                             # base, session, models/, repositories/
│       ├── modules/                        # ideas, research, projects, content, writing_profile, media, publishing, analytics
│       ├── ai/                             # providers/, prompts/, schemas/, orchestrator.py
│       ├── integrations/                   # research/, storage/, cms/, social/
│       └── jobs/                           # models, dispatcher, handlers, worker, scheduler
└── frontend/
    ├── package.json
    ├── vite.config.ts
    ├── tsconfig.json
    └── src/
        ├── app/                            # router, providers, layout
        ├── components/                     # ui primitives, editor, preview, media, feedback
        ├── features/                       # dashboard, ideas, research, content-studio, content-library, calendar, media, analytics, writing-profile, integrations
        ├── services/                       # typed API client & query keys
        ├── hooks/
        ├── schemas/
        └── types/
```

---

## 6. API and Database Dependencies

- **Database**: PostgreSQL 16+ with `pgvector` extension (`vector` type) and `pgcrypto` / UUIDv4 generation.
- **API Contract**: Versioned REST under `/api/v1` with OpenAPI schema auto-generated by FastAPI and consumed by the frontend for type safety.
- **Environment Contract**: Separation of `APP_ENV` (`local`, `staging`, `production`), database URLs, R2 credentials, AI provider keys, and publishing tokens.

---

## 7. Security Considerations

- **No Secrets in Frontend**: Vite `VITE_*` variables may contain only public API base URL and non-sensitive auth config; all LLM, R2, and publishing keys live strictly on the backend.
- **Encryption at Rest**: Integration credentials stored in `publishing_destinations` are encrypted using authenticated symmetric encryption (Fernet / AES-256-GCM keyed from `APP_SECRET_KEY` or dedicated `CREDENTIAL_ENCRYPTION_KEY`) before DB persistence; `credential_reference` never stores plaintext secrets.
- **Strict CORS & CSRF**: Configure explicit allowed origins for the React SPA; use Bearer JWT or `HttpOnly; SameSite=Lax` cookies with CSRF protection if cookie-based.
- **SSRF & Payload Validation**: All external URL fetches pass through a centralized SSRF validator; all file uploads verify magic bytes, MIME type, and file size caps.

---

## 8. Testing Considerations & Requirements

- **Backend**: `pytest`, `pytest-asyncio`, `httpx.AsyncClient` against FastAPI ASGI app, disposable PostgreSQL test DB (via Docker/CI service), mocked external HTTP (`respx` or `pytest-httpx`) for LLM/research/publishing adapters.
- **Frontend**: `vitest`, `@testing-library/react`, `msw` (Mock Service Worker) for API mocks, and `playwright` for critical E2E flows (idea -> brief -> variants -> edit -> approve -> mock publish).

---

## 9. Acceptance Criteria

- [ ] Monorepo structure cleanly separates `backend/`, `frontend/`, and `infra/` without microservices overhead.
- [ ] All domain logic and authorization reside in `backend/app/modules/`.
- [ ] Same codebase runs both API (`uvicorn app.main:app`) and worker (`python -m app.jobs.worker`).
- [ ] All AI and publishing integrations sit behind typed Python protocols/ABCs.
- [ ] No external API or CMS is coupled directly to core domain models.

---

## 10. Implementation Dependencies

- Depends on `00-repository-assessment.md` (baseline verified).
- Unlocks `02-database-implementation.md` and `03-backend-implementation.md`.

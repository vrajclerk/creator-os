# 03 - Backend Implementation Plan

## 1. Objective

Implement the FastAPI modular monolith backend (`backend/app/`) and durable background worker process, exposing a consistent, versioned `/api/v1` REST API with strict domain service boundaries, standardized error handling, idempotency, and zero direct coupling to external providers.

---

## 2. Existing Implementation Analysis

- No backend codebase exists in `D:\AI Content Generator`.
- `creatoros-implementation-docs/backend/backend-design.md` defines the module layout, core service boundaries, provider ABCs, job claiming pattern, and 28 baseline API endpoints.
- **API Assessment Findings (Gaps in `backend-design.md`)**:
  1. Missing authentication & health endpoints (`/auth/*`, `/healthz`, `/readyz`).
  2. Missing Dashboard aggregation endpoint (`/dashboard`).
  3. Missing Idea conversion endpoint (`POST /ideas/{idea_id}/convert`) and Project CRUD (`PATCH/DELETE /projects/{project_id}`).
  4. Missing Research Claim & Source management endpoints (`GET /projects/{id}/claims`, `PATCH /claims/{claim_id}`, `POST /projects/{id}/sources`, `POST /projects/{id}/brief/generate`).
  5. Missing Content Library search, duplicate-check, and feedback endpoints (`GET /variants`, `POST /variants/check-duplicates`, `POST /variants/{id}/feedback`).
  6. Missing Writing Profile & Writing Samples endpoints (`GET/PUT /writing-profile`, `GET/POST/DELETE /writing-samples`, `POST /writing-profile/proposals/{id}/apply`).
  7. Missing Media attach/delete and Carousel PDF export endpoints.
  8. Missing Destination verification/management (`PATCH/DELETE /destinations/{id}`, `POST /destinations/{id}/test`), Publish Job cancel (`POST /publish-jobs/{id}/cancel`), Calendar view (`GET /calendar`), and Manual Export (`GET /variants/{id}/export`).
  9. Missing Manual Analytics snapshot endpoint (`POST /analytics/manual-snapshot`) and Recommendations/Weekly Report endpoints.
  10. Missing Jobs list & cancel endpoints (`GET /jobs`, `POST /jobs/{id}/cancel`).

---

## 3. Required Changes

Create the complete `backend/` Python 3.13 package using FastAPI, Pydantic v2, SQLAlchemy 2.x (async), Alembic, `httpx`, and `structlog`. Implement all baseline endpoints from `backend-design.md` plus the missing operational endpoints identified above.

---

## 4. Proposed Implementation

### 4.1 Package & Directory Layout

```text
backend/
├── pyproject.toml
├── alembic.ini
├── migrations/
├── tests/
└── app/
    ├── main.py                      # FastAPI app factory, lifespan, CORS, exception handlers
    ├── core/
    │   ├── config.py                # Pydantic BaseSettings (env validation)
    │   ├── security.py              # Password hashing, JWT issue/verify, Fernet credential vault
    │   ├── logging.py               # JSON structured logging + correlation_id/job_id contextvars
    │   ├── errors.py                # Typed AppError hierarchy & RFC7807/consistent JSON error handler
    │   └── rate_limit.py            # Simple DB/in-memory rate limiter for expensive AI endpoints
    ├── api/v1/
    │   ├── router.py                # Aggregates all v1 routers
    │   ├── deps.py                  # get_db, get_current_user, require_idempotency_key
    │   └── routers/                 # auth, health, dashboard, ideas, projects, research, variants, media, writing_profile, publishing, analytics, jobs
    ├── db/
    │   ├── base.py
    │   ├── session.py
    │   ├── models/
    │   └── repositories/
    ├── modules/                     # Domain services & Pydantic schemas per bounded context
    │   ├── ideas/
    │   ├── research/
    │   ├── projects/
    │   ├── content/                 # ContentGenerationService, VersionService, QualityService, ApprovalService
    │   ├── writing_profile/
    │   ├── media/
    │   ├── publishing/
    │   └── analytics/
    ├── ai/                          # Provider ABCs, Gemini/OpenAI/Ollama adapters, prompt loader, orchestrator
    ├── integrations/                # research/, storage/, cms/, social/
    └── jobs/
        ├── dispatcher.py            # Enqueue durable jobs with idempotency keys
        ├── handlers.py              # Routes job_type -> domain service handler
        ├── worker.py                # CLI runner: poll/claim via SKIP LOCKED + lease reaper
        └── scheduler.py             # Periodic checks (scheduled publish_jobs, metrics sync, weekly report)
```

### 4.2 Final Proposed API Endpoint Inventory (`/api/v1`)

All list endpoints support `?limit=&offset=` (or cursor) pagination, UUID path parameters, UTC ISO-8601 timestamps, and uniform error responses:
`{"error": {"code": "...", "message": "...", "details": {...}, "correlation_id": "..."}}`.

| Domain | Endpoints | Notes / Idempotency & Concurrency |
|---|---|---|
| **Health** | `GET /healthz`, `GET /readyz` | `/readyz` checks DB `SELECT 1`. |
| **Auth** | `POST /api/v1/auth/session` (optional exchange), `GET /api/v1/auth/me` | **Locked Decision**: Supabase Auth JWT verification (`JWKS` RS256/ES256 via `SUPABASE_URL` or `SUPABASE_JWT_SECRET` HS256, mapping `sub` -> `users.id`). Deterministic test JWT signer used in `APP_ENV=test`. |
| **Dashboard** | `GET /api/v1/dashboard` | Returns counts & recent items: inbox ideas, drafts in review, approved, scheduled, published, failed jobs. |
| **Ideas** | `POST /api/v1/ideas`, `GET /api/v1/ideas`, `GET /api/v1/ideas/{id}`, `PATCH /api/v1/ideas/{id}`, `DELETE /api/v1/ideas/{id}`, `POST /api/v1/ideas/{id}/convert` | `POST /ideas` checks `input_hash` for duplicate submission warning; `/convert` creates a `content_project` atomically. |
| **Projects & Brief** | `POST /api/v1/projects`, `GET /api/v1/projects`, `GET /api/v1/projects/{id}`, `PATCH /api/v1/projects/{id}`, `DELETE /api/v1/projects/{id}`, `POST /api/v1/projects/{id}/brief/generate`, `PATCH /api/v1/projects/{id}/brief` | `POST /brief/generate` enqueues `generate_master_brief` job (202 Accepted). |
| **Research & Claims** | `POST /api/v1/projects/{id}/research`, `GET /api/v1/projects/{id}/research`, `GET /api/v1/projects/{id}/claims`, `POST /api/v1/projects/{id}/sources`, `PATCH /api/v1/claims/{claim_id}` | `POST /research` enqueues `research_project` job (202 Accepted). `POST /sources` validates URL against SSRF. |
| **Generation & Variants** | `POST /api/v1/projects/{id}/generate`, `GET /api/v1/variants`, `GET /api/v1/variants/{id}`, `PATCH /api/v1/variants/{id}`, `POST /api/v1/variants/{id}/regenerate-section`, `GET /api/v1/variants/{id}/versions`, `POST /api/v1/variants/{id}/restore-version`, `POST /api/v1/variants/check-duplicates`, `POST /api/v1/variants/{id}/feedback` | `PATCH /variants/{id}` requires `expected_version` (optimistic lock -> `409` on stale edit); auto-creates new `content_versions` row & invalidates approval if previously approved. |
| **Approval** | `POST /api/v1/variants/{id}/approve`, `POST /api/v1/variants/{id}/request-changes` | Records `approval_events`, requires acknowledging quality warnings if unresolved claims exist. |
| **Media & Carousel** | `POST /api/v1/media/upload-url`, `POST /api/v1/media/complete-upload`, `POST /api/v1/projects/{id}/media/generate`, `GET /api/v1/projects/{id}/media`, `PATCH /api/v1/media/{id}`, `DELETE /api/v1/media/{id}`, `POST /api/v1/variants/{id}/media/attach`, `POST /api/v1/variants/{id}/carousel/export-pdf` | Validates MIME, size, dimensions; `/upload-url` issues presigned R2 PUT URL. |
| **Writing Profile** | `GET /api/v1/writing-profile`, `PUT /api/v1/writing-profile`, `POST /api/v1/writing-profile/proposals/{id}/apply`, `GET /api/v1/writing-samples`, `POST /api/v1/writing-samples`, `DELETE /api/v1/writing-samples/{id}` | Triggers embedding generation job on sample creation. |
| **Publishing** | `GET /api/v1/destinations`, `POST /api/v1/destinations`, `PATCH /api/v1/destinations/{id}`, `DELETE /api/v1/destinations/{id}`, `POST /api/v1/destinations/{id}/test`, `POST /api/v1/publish-jobs`, `GET /api/v1/publish-jobs/{id}`, `POST /api/v1/publish-jobs/{id}/retry`, `POST /api/v1/publish-jobs/{id}/cancel`, `GET /api/v1/publications`, `GET /api/v1/calendar`, `GET /api/v1/variants/{id}/export` | `POST /publish-jobs` requires `Idempotency-Key` header (or body key), verifies `variant.status == 'approved'` and `approved_version_id == current_version_id`, returns `409`/`422` otherwise. |
| **Analytics** | `GET /api/v1/analytics/overview`, `GET /api/v1/analytics/content/{variant_id}`, `POST /api/v1/analytics/sync`, `POST /api/v1/analytics/manual-snapshot`, `GET /api/v1/analytics/recommendations`, `GET /api/v1/analytics/weekly-reports` | `/sync` enqueues `sync_publication_metrics` job. |
| **Jobs** | `GET /api/v1/jobs`, `GET /api/v1/jobs/{job_id}`, `POST /api/v1/jobs/{job_id}/cancel` | Supports polling by UI or SSE/polling hooks in TanStack Query. |

### 4.3 Worker & Error Classification Architecture

- **Durable Worker Loop (`app/jobs/worker.py`)**:
  1. Polls every 2 seconds (or configurable `WORKER_POLL_INTERVAL_SECONDS`) using `FOR UPDATE SKIP LOCKED` for `jobs` (`status='queued' AND run_after <= NOW()`).
  2. Separately polls `publish_jobs` (`status='queued' AND run_after <= NOW() AND (scheduled_at IS NULL OR scheduled_at <= NOW())`).
  3. Runs a periodic lease reaper every 60s to recover jobs stuck in `running` longer than `WORKER_LEASE_TIMEOUT_SECONDS` (default 600s).
- **Error Taxonomy (`app/core/errors.py`)**:
  - `ValidationError` (422) -> no retry, immediate `failed`.
  - `AuthPermissionError` (401/403) -> no retry, immediate `failed` + owner notification flag.
  - `UnsupportedCapabilityError` (400/501) -> no retry, immediate `failed`.
  - `RateLimitError` (429) -> retry using `Retry-After` header (or exponential backoff + jitter).
  - `TransientProviderError` (5xx / network timeout) -> bounded retry (`2^attempts * 15s`), then `dead_letter`/`failed`.

---

## 5. Files/Modules Expected to Be Created or Modified

- `backend/pyproject.toml` (dependencies: `fastapi`, `uvicorn[standard]`, `pydantic>=2`, `pydantic-settings`, `sqlalchemy[asyncio]`, `asyncpg`, `alembic`, `httpx`, `cryptography`, `pyjwt`, `structlog`, `pgvector`, `pillow`, `boto3`, `pytest`, `pytest-asyncio`, `respx`, `ruff`, `mypy`).
- All files under `backend/app/` and `backend/tests/`.

---

## 6. API and Database Dependencies

- Depends directly on `02-database-implementation.md` models and session factory.
- Provides OpenAPI JSON (`/openapi.json`) for frontend TypeScript types (`04-frontend-implementation.md`).

---

## 7. Security Considerations

- **Owner Isolation**: Every query filters by `user_id == current_user.id` even in single-user mode so multi-user expansion never leaks records.
- **Approval Gate Enforcement**: Enforced in `ApprovalService`, `PublishingService`, and inside the worker right before calling `PublishingProvider`.
- **Rate Limiting**: Protect `/research`, `/generate`, `/media/generate`, and `/brief/generate` with per-user daily/hourly token/request caps.
- **No Secret Leakage**: Redact `Authorization`, `api_key`, `token`, and `encrypted_credentials` in `structlog` processors and Pydantic response models.

---

## 8. Testing Requirements

- **Unit Tests**: State machine transitions (`draft -> generating -> review -> approved -> publishing -> published`), approval invalidation on edit, error classification retry logic, optimistic lock `409 Conflict`.
- **API Integration Tests**: Full FastAPI ASGI tests against disposable PostgreSQL verifying auth rejection (401), unapproved publish rejection (422/409), idempotency key deduplication on `POST /publish-jobs`, and pagination.
- **Worker Tests**: Stale lease recovery, retry backoff scheduling, and crash-safe job claiming.

---

## 9. Acceptance Criteria

- [ ] FastAPI server boots cleanly and `/healthz` + `/readyz` return 200.
- [ ] All `/api/v1` endpoints validate inputs with Pydantic v2 and return standardized error shapes.
- [ ] Worker process claims and executes durable jobs independently of the API process and survives restarts.
- [ ] Unapproved content cannot be queued or dispatched for publishing via any API route.
- [ ] Editing an approved variant creates a new version and invalidates prior approval atomically.

---

## 10. Implementation Dependencies

- **Depends on**: `01-final-architecture.md`, `02-database-implementation.md`.
- **Blocks**: `04-frontend-implementation.md`, `05-ai-content-engine.md`, `06-research-engine.md`, `07-media-and-visual-generation.md`, `08-publishing-integrations.md`.

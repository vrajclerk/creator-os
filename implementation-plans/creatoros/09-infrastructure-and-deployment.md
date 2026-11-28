# 09 - Infrastructure, Deployment, and Operations Plan

## 1. Objective

Establish a low-cost, reproducible local development, CI/CD, and production deployment architecture for CreatorOS—keeping operational overhead minimal for a solo developer while guaranteeing durable job execution, secure secret storage, reliable scheduled publishing, and tested database backups (`creatoros-implementation-docs/infrastructure/deployment-and-operations.md`).

---

## 2. Existing Implementation Analysis

- **Current Repo State**: No Git repository, `.gitignore`, `.env.example`, `Dockerfile`, `docker-compose.yml`, CI workflows, or backup scripts exist in `D:\AI Content Generator`.
- **Host Environment**: Windows workstation with Python `3.13.5`, Node.js `v22.13.1`, and `pnpm 9.15.0`.
- **Cost & Reliability Constraint**: Free sleeping web services (e.g., Render free tier that sleeps after 15m) are acceptable only for local/early prototypes; reliable scheduled publishing and background polling require an always-on worker or external cron trigger.

---

## 3. Required Changes

Create repository hygiene files (`.gitignore`, `.env.example`), local Docker Compose stack (`postgres` + `pgvector` + optional `minio`), production multi-stage Dockerfiles (API + Worker sharing one image), GitHub Actions CI workflow, structured logging, health checks, and PostgreSQL backup/restore scripts.

---

## 4. Proposed Implementation

### 4.1 Environment & Deployment Topology

| Environment | Frontend | Backend API | Worker | Database | Object Storage |
|---|---|---|---|---|---|
| **Local** | `pnpm dev` (Vite) | `uvicorn` (or Docker) | `python -m app.jobs.worker` | Docker `pgvector/pgvector:pg16` | `LocalDiskStorageProvider` or Docker MinIO |
| **Staging** | Cloudflare Pages (preview) | Container host (Fly.io / Railway / VPS) | Separate process/container (same image) | Separate Supabase project / schema | Cloudflare R2 (`creatoros-staging`) |
| **Production** | Cloudflare Pages (static SPA) | Container host (always-on) | Separate process/container (always-on) | Supabase PostgreSQL (`pgvector` enabled) | Cloudflare R2 (`creatoros-prod`) |

- **Zero Unnecessary Paid Services**:
  - Supabase Free tier + Cloudflare Pages Free tier + Cloudflare R2 Free tier (10 GB/month, zero egress fees) + Gemini API free/low-cost tier cover MVP with minimal or zero recurring spend until container hosting is selected (e.g., cheap VPS / Fly.io / Railway).
  - Do **not** provision Redis, managed Kafka, Kubernetes, or paid APM SaaS in MVP.

### 4.2 Local Development & Containerization

- `docker-compose.yml`:
  - `db`: `pgvector/pgvector:pg16` on `localhost:5432` with named volume `pgdata` and healthcheck (`pg_isready`).
  - `minio` (optional profile `storage`): S3-compatible local R2 emulator on ports `9000`/`9001` (with `LocalDiskStorageProvider` as default zero-container fallback for storage).
- `backend/Dockerfile`:
  - Slim Python 3.13 base image, non-root `appuser`, installs dependencies via `pyproject.toml`.
  - Same image runs either `uvicorn app.main:app --host 0.0.0.0 --port 8000` (API) or `python -m app.jobs.worker` (Worker).
- **Scheduled Triggers**:
  - Built-in lightweight scheduler loop inside `worker.py` (or Supabase `pg_cron` calling an internal authenticated endpoint / inserting `jobs` rows) to enqueue `sync_publication_metrics` daily and `generate_weekly_report` weekly.

### 4.3 Observability, Cost Tracking & Backups

- **Structured Logging (`structlog`)**:
  - JSON logs in staging/prod; console formatting in local dev.
  - Standard fields: `timestamp` (UTC), `level`, `request_id`, `job_id`, `user_id`, `provider`, `model`, `prompt_version`, `latency_ms`, `input_tokens`, `output_tokens`, `destination`, `external_id`, `retry_count`, `error_class`.
- **Cost & Quota Controls**:
  - Persist `token_usage` on `content_versions` and `jobs.result` so weekly reports summarize token usage per model/provider.
  - Enforce configurable daily max AI generation jobs (`MAX_DAILY_GENERATION_JOBS`) in `rate_limit.py`.
- **Database Backups & Recovery (`infra/scripts/`)**:
  - `backup_db.ps1` / `backup_db.sh`: runs `pg_dump --format=custom --no-owner` compressed dump, optionally uploads encrypted backup to R2 `backups/` prefix, and logs RPO/RTO verification checklist.
  - Quarterly/milestone restore test script (`restore_db_verify.sh`) restoring dump into a fresh local Postgres container and running `alembic current`.

### 4.4 Environment Variable Matrix (`.env.example` — Names Only)

- **Core**: `APP_ENV`, `APP_SECRET_KEY`, `CREDENTIAL_ENCRYPTION_KEY`, `AUTH_MODE` (`local_jwt` | `supabase_jwt`), `ALLOWED_ORIGINS`.
- **Database**: `DATABASE_URL`, `DATABASE_URL_SYNC` (for Alembic if needed).
- **Supabase (Optional)**: `SUPABASE_URL`, `SUPABASE_JWT_SECRET`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`.
- **Storage**: `STORAGE_BACKEND` (`local` | `r2`), `LOCAL_STORAGE_PATH`, `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`, `R2_PUBLIC_BASE_URL`.
- **AI & Research**: `LLM_PRIMARY_PROVIDER`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `OLLAMA_BASE_URL`, `RESEARCH_SEARCH_PROVIDER`, `TAVILY_API_KEY` (optional), `MAX_DAILY_GENERATION_JOBS`.
- **Publishing**: Only configure enabled adapters (`DEVTO_API_KEY`, `BUFFER_API_KEY`, `PAYLOAD_BASE_URL`, `PAYLOAD_API_KEY`, `GITHUB_TOKEN`, `GITHUB_REPOSITORY`, `HASHNODE_TOKEN`).

---

## 5. Files/Modules Expected to Be Created or Modified

- `.gitignore` (ignore `.env`, `.venv/`, `node_modules/`, `__pycache__/`, `local_storage/`, `dist/`, coverage artifacts)
- `.env.example`
- `docker-compose.yml`
- `backend/Dockerfile`
- `.github/workflows/ci.yml`
- `infra/scripts/{backup_db.sh,backup_db.ps1,restore_verify.sh}`
- `docs/operations-runbook.md` (or inside `infra/README.md`)

---

## 6. API and Database Dependencies

- `GET /healthz` and `GET /readyz` (`03-backend-implementation.md`) used by container orchestrators and deploy smoke checks.
- Alembic migrations (`02-database-implementation.md`) executed as a pre-deploy step before rolling API/Worker containers.

---

## 7. Security Considerations

- **Non-Root Containers**: Run backend and worker processes as non-root UID in Docker.
- **Secret Hygiene**: Separate staging and production credentials; never use production publishing tokens in local `.env` or CI.
- **Credential Scrubbing**: `structlog` processor redacts keys matching `*key*`, `*token*`, `*secret*`, `*password*`, `authorization`.
- **HTTPS & Security Headers**: Terminate TLS at Cloudflare Pages / container host proxy; enable HSTS, `X-Content-Type-Options: nosniff`, and strict CORS allowlist.

---

## 8. Testing Requirements

- **Docker Build & Compose Smoke Test**: Build `backend/Dockerfile`, start `db` + `api` + `worker`, run `alembic upgrade head`, and verify `/readyz` returns `200`.
- **CI Pipeline Checks**: Run `ruff check`, `mypy`, `pytest` (with Postgres service container), frontend `tsc --noEmit`, `eslint`, `vitest`, and `vite build` on every commit/PR.
- **Backup/Restore Drill**: Verify `pg_dump` -> `pg_restore` succeeds cleanly against a fresh database.

---

## 9. Acceptance Criteria

- [ ] New developer/environment can boot local Postgres+pgvector, API, Worker, and Frontend cleanly via documented commands.
- [ ] `.env.example` documents every required and optional variable without any real secret values.
- [ ] CI pipeline automatically validates linting, type-checking, migrations, backend tests, and frontend build.
- [ ] Database backup and restore verification scripts exist and are tested.

---

## 10. Implementation Dependencies

- **Depends on**: `01-final-architecture.md`, `02-database-implementation.md`, `03-backend-implementation.md`, `04-frontend-implementation.md`.
- **Blocks**: Staging/Production deployment in Phase 5/6.

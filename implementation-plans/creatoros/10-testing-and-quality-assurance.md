# 10 - Testing and Quality Assurance Plan

## 1. Objective

Define a comprehensive, pragmatic verification strategy covering every layer of CreatorOS—ensuring schema integrity, SSRF/upload security, approval-gate enforcement, idempotent publishing, AI schema compliance, and frontend editorial reliability (`creatoros-implementation-docs/backend/backend-design.md` §7 & `planning/acceptance-criteria.md`).

---

## 2. Existing Implementation Analysis

- No test runner, fixtures, mocks, linters, or CI checks currently exist in `D:\AI Content Generator`.
- **Testing Constraints**:
  - Tests must run reliably offline in CI without calling live paid LLM APIs or live social/publishing accounts.
  - Database tests must run against real PostgreSQL (with `pgvector`), not SQLite mocks, so `FOR UPDATE SKIP LOCKED`, `JSONB`, `UUID`, `CHECK` constraints, and partial unique indexes behave identically to production.

---

## 3. Required Changes

Establish `backend/tests/` (`pytest`, `pytest-asyncio`, `httpx`, `respx`), `frontend/src/**/*.test.tsx` (`vitest`, `@testing-library/react`, `msw`), `frontend/e2e/` (`playwright`), and static analysis gates (`ruff`, `mypy`, `tsc`, `eslint`) wired into GitHub Actions CI.

---

## 4. Proposed Implementation

### 4.1 Testing Pyramid & Tooling

| Layer | Tools | Scope & Execution Target |
|---|---|---|
| **Static Analysis** | `ruff` (lint + format), `mypy` (strict types), `tsc --noEmit`, `eslint` | Every file on every PR/commit. |
| **Backend Unit Tests** | `pytest`, `MockLLMProvider` | State transitions, `QualityService` deterministic checks, `VersionService` diff/invalidation, SSRF IP/CIDR rules, upload magic bytes, error taxonomy, Markdown->Lexical converter. |
| **Backend Contract Tests** | `pytest` + `respx` (mocked HTTP) | `GeminiProvider`, `OpenAICompatibleProvider`, `SafeHTTPFetcher`, `DevToAdapter`, `BufferAdapter`, `PayloadCMSAdapter`, `GitHubPRAdapter`. |
| **Backend Integration Tests** | `pytest` + `httpx.AsyncClient` + real PostgreSQL container | Full `/api/v1` endpoints, Alembic upgrade/downgrade cycle, `FOR UPDATE SKIP LOCKED` concurrency, approval bypass attempts, publish idempotency & timeout reconciliation. |
| **Frontend Unit/Component** | `vitest`, `@testing-library/react`, `msw` | Autosave debounce & `409 Conflict` UI, Content Studio tabs, Carousel slide reorder, Approval warning gate, capability-gated External tab. |
| **End-to-End (Smoke)** | `playwright` | Core golden path against local API+Worker+DB using `MockLLMProvider` and mocked publishing adapter. |

### 4.2 Mandatory Critical Test Suites (Mapped to `acceptance-criteria.md`)

1. **Approval & Immutability Suite (`tests/integration/test_approval_gate.py`)**:
   - Creating a `publish_job` for a `draft`, `review`, or `failed` variant returns `422`.
   - Editing an `approved` variant creates `version N+1`, sets `status='review'`, clears `approved_version_id`, logs `approval_events(action='invalidated')`, and prevents queued jobs for `version N` from publishing.
   - Attempting to mutate a `published` `content_versions` row fails.
2. **Publishing Idempotency & Reconciliation Suite (`tests/integration/test_publishing_idempotency.py`)**:
   - Submitting the same `Idempotency-Key` twice returns the existing `publish_job` without creating a second job.
   - Submitting the same `Idempotency-Key` with a modified payload returns `409 Conflict`.
   - Partial unique index blocks two active jobs for the same `(variant_id, version_id, destination_id, action)`.
   - Simulating an HTTP read timeout on `DevToAdapter.create_draft` triggers `fetch_publication` reconciliation on retry instead of creating a duplicate post.
3. **SSRF & Upload Security Suite (`tests/unit/test_security_guards.py`)**:
   - Blocks loopback (`127.0.0.1`, `::1`), RFC1918 (`10.x`, `172.16.x`, `192.168.x`), cloud metadata (`169.254.169.254`), `file://`, `gopher://`, and HTTP 302 redirects to internal IPs.
   - Rejects `.png` upload with `<html>` magic bytes, oversized upload, and `<svg>` containing `<script>` tags.
   - Verifies provider secrets never appear in API JSON responses or captured `structlog` output.
4. **Worker Concurrency & Lease Recovery (`tests/integration/test_worker_jobs.py`)**:
   - Two concurrent worker claim calls pick two different queued jobs via `FOR UPDATE SKIP LOCKED`.
   - Expired `locked_at` job is reclaimed by `LeaseReaper` and retried cleanly.
5. **AI Schema & Quality Guardrails (`tests/unit/test_ai_quality.py`)**:
   - `MasterBrief` forces `personal_experience.details = None` when user did not supply experience.
   - Deterministic `QualityService` flags unverified claims, missing source IDs, buzzwords, DEV.to >4 tags, and exact `content_hash` duplicates.

### 4.3 Test Isolation & Fixtures

- Each integration test runs inside a per-test transaction rollback or clean truncated schema on a dedicated `creatoros_test` PostgreSQL database.
- `MockLLMProvider` loads deterministic JSON fixtures from `backend/tests/fixtures/llm/` so AI tests are fast, deterministic, and cost \$0.

---

## 5. Files/Modules Expected to Be Created or Modified

- `backend/tests/conftest.py`
- `backend/tests/fixtures/{llm,research,publishing}/*`
- `backend/tests/unit/*`
- `backend/tests/contract/*`
- `backend/tests/integration/*`
- `frontend/src/**/*.test.{ts,tsx}`
- `frontend/e2e/golden-path.spec.ts`
- `.github/workflows/ci.yml`

---

## 6. API and Database Dependencies

- Requires disposable PostgreSQL 16 + `pgvector` container in local dev (`docker-compose.yml`) and CI (`services: postgres`).
- Tests exercise every table and `/api/v1` router defined in `02` and `03`.

---

## 7. Security Considerations

- Never run tests against production Supabase or production publishing API keys; enforce `APP_ENV=test` guard in `conftest.py` that aborts if `DATABASE_URL` does not point to local/test DB or if live keys are accidentally invoked during `Mock` tests.
- Include automated log-redaction assertion in security test suite.

---

## 8. Testing Requirements

- Minimum bar before merging any phase:
  - 100% pass rate on `ruff`, `mypy`, `tsc`, `eslint`, and all `pytest` + `vitest` suites.
  - Zero skipped security or approval-gate tests.

---

## 9. Acceptance Criteria

- [ ] Every milestone from Phase 1 to Phase 6 ships with matching unit, contract, and integration tests.
- [ ] Real PostgreSQL migration round-trip (`upgrade -> downgrade -> upgrade`) passes in CI.
- [ ] All security invariants (SSRF, upload validation, secret redaction, approval bypass prevention) have automated regression tests.
- [ ] Golden-path Playwright E2E test passes against local stack with mock providers.

---

## 10. Implementation Dependencies

- **Depends on**: Every implementation module (`02` through `09`).
- **Blocks**: Phase sign-off gates in `11-implementation-sequence.md`.

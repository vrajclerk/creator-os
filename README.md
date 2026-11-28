# CreatorOS

Personal AI-powered content creation and publishing platform.

CreatorOS turns a single idea, URL, rough note, or trend into a research-backed **Master Brief** and three platform-native content outputs—while keeping PostgreSQL as the system of record, Markdown as the canonical editable format, and human approval mandatory before publishing.

## Core Workflow

1. **Idea Intake** — Capture raw ideas, reference URLs, notes, trends, or existing content with duplicate input detection.
2. **Research & Claim Verification** — Collect sources safely (SSRF-hardened fetcher + URL caching + pluggable web search), extract atomic claims, link claims to supporting sources, and flag unverified claims.
3. **Master Brief** — Synthesize a schema-validated editorial brief separating verified facts, opinions, and user-provided personal experience (never fabricated).
4. **Platform-Native Generation** *(Phase 2)* — Generate and edit LinkedIn posts/carousels, Portfolio SEO articles, and External adaptations (DEV.to, optional Hashnode, manual Medium export) independently with immutable version history.
5. **Media & Carousels** *(Phase 3)* — Object storage (Cloudflare R2 / local), upload validation, template graphics, and HTML/CSS-to-PNG/PDF carousel export.
6. **Review & Idempotent Publishing** *(Phase 5)* — Version-bound approval gate, explicit provider capability flags, `Idempotency-Key` protection, and destination adapters (Payload CMS, GitHub PR, DEV.to, Buffer, manual export).
7. **Analytics & Personalization** *(Phases 4 & 6)* — `pgvector` writing-sample retrieval, duplicate detection, and metrics snapshots.

## Architecture & Tech Stack

- **Architecture Style**: Modular monolith (`backend/app` FastAPI API + separate durable worker process sharing the same codebase).
- **Backend**: Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.x (async), Alembic, `httpx`.
- **Database**: PostgreSQL 16+ with `pgvector` (`FOR UPDATE SKIP LOCKED` durable job queue).
- **Authentication**: Supabase Auth JWT verification (`HS256` / `JWKS`) + encrypted integration credential vault.
- **Frontend**: React 18, Vite, TypeScript, Tailwind CSS, TanStack Query, React Hook Form + Zod, React Router.
- **AI Providers**: `LLMProvider` abstraction (`GeminiProvider`, `OpenAICompatibleProvider`, `OllamaProvider`, `MockLLMProvider`).

## Repository Structure

```text
.
├── backend/                          # FastAPI modular monolith, worker, Alembic migrations, pytest suite
├── frontend/                         # React + Vite + TypeScript editorial workspace
├── creatoros-implementation-docs/    # Product & system architecture specifications
├── implementation-plans/creatoros/   # Repository assessment, phase plans (00–11), and TASKS.md
├── .github/workflows/ci.yml          # Backend & frontend CI checks
├── docker-compose.yml                # Local PostgreSQL (pgvector) & optional MinIO
└── .env.example                      # Environment variable template (no real secrets)
```

## Local Development Setup

### 1. Configure Environment Variables

Copy `.env.example` to `.env` and populate your local values:

```bash
cp .env.example .env
```

Never commit `.env` or place API keys inside `VITE_*` frontend variables.

### 2. Start PostgreSQL (`pgvector`)

Using Docker Compose:

```bash
docker compose up -d db
```

*(Or point `DATABASE_URL` and `DATABASE_URL_SYNC` to an existing PostgreSQL 16+ / Supabase instance.)*

### 3. Backend (API & Durable Worker)

```bash
cd backend
pip install -e ".[dev]"

# Apply database migrations
alembic upgrade head

# Start FastAPI server (http://localhost:8000)
uvicorn app.main:app --reload --port 8000

# In a separate terminal, start the background job worker
python -m app.jobs.worker
```

### 4. Frontend

```bash
cd frontend
pnpm install
pnpm dev
```

The Vite dev server runs at `http://localhost:5173`.

## Testing & Verification

### Backend

```bash
cd backend
python -m pytest -v
```

### Frontend

```bash
cd frontend
pnpm typecheck
pnpm test
pnpm build
```

## Documentation & Roadmap

- Specifications: [`creatoros-implementation-docs/README.md`](creatoros-implementation-docs/README.md)
- Implementation Plans: [`implementation-plans/creatoros/11-implementation-sequence.md`](implementation-plans/creatoros/11-implementation-sequence.md)
- Task Breakdown: [`implementation-plans/creatoros/TASKS.md`](implementation-plans/creatoros/TASKS.md)

### Current Status

- **Phase 0 & Phase 1**: Implemented (repo setup, Supabase JWT auth, core schema migration `0001`, Ideas, Projects, durable `jobs` worker, `LLMProvider`, SSRF-safe Research + Claim extraction, Master Brief synthesis, and Phase 1 Dashboard/Inbox/Research UI).
- **Phases 2–6**: Planned in `implementation-plans/creatoros/` and ready for phased implementation.

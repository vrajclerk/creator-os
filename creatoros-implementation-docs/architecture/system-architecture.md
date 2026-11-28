# System Architecture

## 1. Architecture style

Use a modular monolith.

One FastAPI application owns domain logic and exposes versioned REST endpoints. A worker process executes long-running jobs. PostgreSQL is the system of record. External services are accessed through adapters.

Do not deploy each logical module as a separate microservice.

## 2. Logical modules

| Module | Responsibility |
|---|---|
| Identity/configuration | User profile, integrations, credentials references |
| Ideas | Raw idea intake and triage |
| Research | URL ingestion, search results, source extraction, claim tracking |
| Content projects | Master brief and lifecycle |
| AI orchestration | Model selection, prompts, structured outputs, retries |
| LinkedIn engine | LinkedIn-specific writing and visual package |
| Portfolio engine | Long-form SEO article |
| External engine | Platform-specific article adaptation |
| Media | Uploads, generated assets, variants, exports |
| Publishing | Destination adapters, scheduling, publish jobs |
| Analytics | Metrics snapshots and comparisons |
| Personalization | Writing profile, samples, feedback |

## 3. Recommended stack

- Frontend: React, Vite, TypeScript.
- UI: Tailwind CSS, accessible component primitives.
- Server state: TanStack Query.
- Local UI state: Zustand only where needed.
- Forms/validation: React Hook Form + Zod.
- Backend: FastAPI, Pydantic, SQLAlchemy or SQLModel, Alembic.
- Database: PostgreSQL (Supabase initially).
- Semantic retrieval: pgvector extension.
- Object storage: Cloudflare R2 via S3-compatible API.
- AI: provider abstraction; start with an eligible low-cost Gemini API model, keep OpenAI-compatible and local provider options.
- Scheduler: Supabase Cron or a small worker scheduler for early version.
- Queue: PostgreSQL-backed durable jobs initially; introduce Redis/Celery only when required.
- Deployment: static frontend host plus reliable FastAPI worker/API host.

## 4. Core architecture principles

1. PostgreSQL is the source of truth.
2. Markdown is the canonical editable content representation.
3. Platform-specific formats are generated through adapters.
4. AI providers are replaceable.
5. Publishing providers are replaceable.
6. Human approval is a domain rule, not merely a UI convention.
7. Background operations are durable and observable.
8. Every generation records model, prompt version, timestamps, and errors where available.
9. External publishing is never assumed to be available until verified.
10. Store originals and derived media separately.

## 5. Main workflow

1. User creates an idea.
2. Backend creates a content project.
3. Research job gathers sources and extracts relevant claims.
4. User reviews/edits the research brief.
5. AI generates a master content brief.
6. LinkedIn, portfolio, and external engines generate independent variants.
7. Quality checks evaluate claims, style, SEO, duplication, and completeness.
8. User edits and approves each variant.
9. Publishing job dispatches to the selected adapter.
10. Publication record stores destination ID and URL.
11. Analytics jobs collect available metrics.

## 6. Background jobs

Long-running generation and publishing must not execute inside normal request/response handlers.

Suggested job types:
- `research_project`
- `generate_master_brief`
- `generate_linkedin_variant`
- `generate_portfolio_variant`
- `generate_external_variant`
- `generate_media_asset`
- `publish_variant`
- `sync_publication_metrics`
- `generate_weekly_report`

Job requirements:
- Durable status.
- Attempts and retry count.
- Lease/lock or equivalent to avoid concurrent processing.
- Exponential backoff for transient failures.
- Dead-letter/failed state.
- Idempotency key for side-effecting operations.
- Structured logs with correlation/job ID.

## 7. API conventions

- Prefix: `/api/v1`.
- JSON request/response.
- UUID identifiers.
- UTC timestamps in ISO-8601.
- Consistent error shape.
- Pagination for lists.
- Idempotency key on publishing endpoints.
- Do not return provider secrets.
- Validate all platform payloads before dispatch.

## 8. Security

- Keep API keys and OAuth tokens server-side.
- Encrypt third-party credentials at rest or use a managed secrets service.
- Use least privilege for GitHub and CMS credentials.
- Apply RLS if Supabase client access is used; never rely on frontend filtering for authorization.
- Validate file MIME type, extension, and size.
- Use signed upload/download URLs where appropriate.
- Prevent SSRF in URL ingestion: block private IP ranges, localhost, metadata endpoints, unsupported schemes, and redirect-based bypasses.
- Sanitize HTML and Markdown previews.
- Rate-limit expensive generation endpoints.
- Keep an audit trail for approvals and publishing.

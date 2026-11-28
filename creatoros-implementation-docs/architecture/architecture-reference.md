# CreatorOS Architecture Reference

This is the standalone architecture document. It is intended to be reviewed independently and supplied to an IDE coding agent as the primary system-design reference.

## 1. Product architecture

CreatorOS is a personal AI content operating system. One input idea produces a research-backed master brief and three platform-native outputs:

- LinkedIn: concise storytelling, hook, CTA, image or carousel.
- Portfolio: comprehensive SEO-friendly technical article.
- External: audience-adapted article for platforms such as DEV.to and optionally Hashnode.

The application is the source of truth. Publishing platforms are destinations.

## 2. Architecture style and deployment topology

Use a modular monolith:

- React/Vite frontend.
- FastAPI API application.
- Separate worker process using the same backend codebase.
- PostgreSQL database.
- Object storage for images and exports.
- Provider adapters for LLM, research, CMS, and publishing APIs.

Do not introduce microservices, Kubernetes, Redis, or a dedicated vector database in the first release unless measured needs justify them.

## 3. Full architecture diagram

```mermaid
flowchart TB
  USER[Owner]
  UI[React + Vite + TypeScript]

  subgraph APP[FastAPI Modular Monolith]
    API[REST API]
    IDEA[Idea Intake]
    RES[Research and Claim Verification]
    BRIEF[Master Brief Builder]
    ORCH[AI Orchestrator]
    LI[LinkedIn Engine]
    PORT[Portfolio Blog Engine]
    EXT[External Platform Engine]
    STYLE[Writing Profile and Samples]
    MEDIA[Media and Carousel Engine]
    APPROVAL[Review and Approval]
    PUBLISH[Publishing Adapters]
    METRICS[Analytics]
  end

  subgraph JOBS[Async Execution]
    JOBDB[Durable Job Records]
    WORKER[Worker Process]
    CRON[Scheduled Trigger]
  end

  subgraph DBLAYER[Storage]
    PG[(PostgreSQL)]
    VECTOR[(pgvector)]
    OBJECT[(Cloudflare R2)]
  end

  subgraph EXT_SERVICES[External Services]
    MODELS[Gemini / OpenAI-compatible / Ollama]
    SOURCES[Official Docs / RSS / Search / URL Sources]
    PAYLOAD[Payload CMS]
    BUFFER[Buffer API]
    DEVTO[DEV.to Forem API]
    HASHNODE[Hashnode API, if eligible]
    GITHUB[GitHub API]
  end

  USER --> UI --> API
  API --> IDEA
  API --> BRIEF
  API --> APPROVAL
  IDEA --> PG
  RES --> SOURCES
  RES --> PG
  BRIEF --> ORCH
  STYLE --> PG
  ORCH --> MODELS
  ORCH --> LI
  ORCH --> PORT
  ORCH --> EXT
  LI --> MEDIA
  PORT --> MEDIA
  EXT --> MEDIA
  MEDIA --> OBJECT
  API --> JOBDB
  JOBDB --> WORKER
  CRON --> JOBDB
  WORKER --> RES
  WORKER --> ORCH
  WORKER --> PUBLISH
  PUBLISH --> PAYLOAD
  PUBLISH --> BUFFER
  PUBLISH --> DEVTO
  PUBLISH --> HASHNODE
  PUBLISH --> GITHUB
  PUBLISH --> PG
  METRICS --> BUFFER
  METRICS --> PG
  PG <--> VECTOR
```

## 4. Data flow

1. Idea submitted.
2. Project created.
3. Research sources retrieved and stored.
4. Claims extracted and linked to sources.
5. Master brief created.
6. User reviews the brief.
7. Independent engines generate variants.
8. Quality gates run.
9. User edits and approves each variant.
10. Publishing job executes through a destination adapter.
11. Publication metadata is stored.
12. Metrics are collected where available.
13. Performance insights inform future topic and format recommendations.

## 5. Data ownership and source of truth

PostgreSQL owns:
- Ideas.
- Projects.
- Research runs.
- Sources and claims.
- Master briefs.
- Content variants and versions.
- Writing profile.
- Prompt versions.
- Publishing destinations.
- Jobs and publication records.
- Analytics snapshots.

R2 owns:
- Original uploaded media.
- Generated source images.
- Derived previews.
- Carousel slide exports.
- PDFs and other generated artifacts.

Store object keys and metadata in PostgreSQL. Do not store image binary data in PostgreSQL.

## 6. Technology decisions

| Layer | Decision | Reason |
|---|---|---|
| UI | React + Vite + TypeScript | Existing skills and maintainable component ecosystem |
| Backend | FastAPI | Python ecosystem for AI and integrations |
| Database | PostgreSQL/Supabase | Relational model, JSONB, pgvector |
| ORM/migrations | SQLAlchemy + Alembic | Explicit schema management |
| Storage | Cloudflare R2 | S3 compatibility and low egress cost |
| AI | Provider interface, Gemini first | Low-cost initial inference and replaceability |
| Research | Official sources, RSS, search adapters | Traceability and source diversity |
| Async | DB-backed jobs and worker | Avoid infrastructure too early |
| Scheduling | Supabase Cron initially | Low operational overhead |
| LinkedIn distribution | Buffer | Avoid depending on restricted direct LinkedIn access |
| Portfolio | Existing Payload CMS if confirmed | Preserve current portfolio workflow |
| External article | DEV.to first | Documented article API |
| Git deployment | GitHub PR flow | Reviewable content deployment |

## 7. Integration constraints to verify

These are implementation constraints, not assumptions of guaranteed access:

- LinkedIn API permissions and product access are restricted; Buffer is the initial scheduling route.
- Buffer GraphQL API capabilities, plan limits, and channel support must be checked against current docs.
- Medium is not a viable new API integration path according to its current integration-token policy; support manual publish/import.
- DEV.to Forem API supports Markdown article creation and draft/publish state; verify current schema and rate limits.
- Hashnode GraphQL API access may require an active Pro publication; verify current plan entitlement before implementing.
- daily.dev public API is primarily a discovery/feed capability; Squad publishing is conditional on eligibility.
- Payload CMS API and Lexical schema must be inspected in the actual portfolio repository.
- GitHub API supports repository content operations; use a branch and pull request rather than writing directly to production.

## 8. Security and reliability

- No secrets in frontend bundles.
- Encrypt credentials or use managed secret storage.
- Least-privilege access for each integration.
- Validate URL ingestion against SSRF.
- Validate image MIME types and size.
- Keep user authorization checks in backend services.
- Use database constraints and transactions.
- Use idempotency keys for publishing.
- Record all state transitions and approval actions.
- Retry transient errors with exponential backoff.
- Never automatically publish unapproved content.

## 9. Key design trade-offs

### Markdown vs platform-native JSON
Markdown is the canonical editable format. Convert to Lexical, DEV.to payload, or other platform-specific representation in the adapter.

### PostgreSQL vs document database
The domain is relational. Use JSONB only for variable provider metadata, not as a replacement for relational tables.

### n8n vs application-owned workflows
Keep core domain logic in FastAPI. Use n8n optionally for peripheral integrations, not as the source of truth.

### AI browser automation vs API providers
Do not automate the ChatGPT web UI. Use supported APIs for application workflows and use ChatGPT Go manually as a premium editing/review tool.

### Fine-tuning vs retrieval
Start with a writing profile and retrieval of approved samples. Fine-tuning is unnecessary for the first version.

## 10. Initial deployment topology

- Frontend: Cloudflare Pages or another suitable static host.
- API: reliable FastAPI hosting.
- Worker: separate process/container from the same codebase.
- Database: Supabase PostgreSQL.
- Storage: Cloudflare R2.
- Scheduled triggers: Supabase Cron.
- Secrets: hosting secret store and encrypted integration credential storage.

Do not rely on ephemeral local filesystems for uploaded media or durable job state.

## 11. Architecture acceptance checklist

- [ ] One idea can own multiple content variants.
- [ ] Each variant has independent versions and status.
- [ ] Research claims are linked to sources.
- [ ] Markdown is stored as canonical content.
- [ ] Platform adapters are isolated from domain logic.
- [ ] LLM providers are replaceable.
- [ ] Background jobs are durable.
- [ ] Publishing requires approval.
- [ ] Publishing retries are idempotent.
- [ ] Original media is retained in object storage.
- [ ] All timestamps are UTC.
- [ ] Secrets are not exposed to the browser.

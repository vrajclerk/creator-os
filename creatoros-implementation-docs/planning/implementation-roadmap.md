# Implementation Roadmap

Estimate: 8-12 weeks for a solo developer working consistently. This is an approximate planning estimate and should be recalibrated after repository inspection.

## Phase 0: Repository and product discovery (2-3 days)

- Inspect existing portfolio repository and CMS.
- Inspect existing deployment and authentication patterns.
- Confirm Payload CMS/Lexical status.
- Confirm desired first publishing destination.
- Validate current vendor API access and free-tier eligibility.
- Create architecture decision records.

Deliverable: verified technical baseline and implementation backlog.

## Phase 1: Core foundation (Week 1-2)

- React/Vite dashboard shell.
- FastAPI modular monolith.
- PostgreSQL models and migrations.
- Authentication/authorization.
- Ideas and content projects.
- Durable job table and worker.
- AI provider interface.
- Basic master brief generation.

Acceptance: submit an idea and save/retrieve a master brief.

## Phase 2: Three content engines (Week 3-4)

- Versioned prompt templates.
- LinkedIn engine.
- Portfolio article engine.
- External adaptation engine.
- Markdown editor and preview.
- Content version history.
- Basic quality checks.

Acceptance: one project produces three independently editable variants.

## Phase 3: Media and carousel (Week 5-6)

- R2 integration.
- Upload and asset metadata.
- Image prompt generation.
- Template-based SVG/HTML graphics.
- Carousel slide model and editor.
- PDF export.
- Aspect-ratio-safe previews.

Acceptance: create and export a carousel while retaining original assets.

## Phase 4: Personalization and library (Week 7-8)

- Writing profile.
- Approved writing samples.
- Retrieval of relevant samples.
- Content search.
- Exact and semantic duplicate detection.
- User feedback.
- Prompt version comparison.

Acceptance: future generation uses approved writing samples and flags likely duplication.

## Phase 5: Publishing (Week 9-10)

- Payload adapter if confirmed.
- Buffer adapter.
- DEV.to adapter.
- GitHub PR adapter if needed.
- Manual Medium export.
- Optional Hashnode adapter after entitlement verification.
- Approval workflow and idempotency.

Acceptance: approved content can be saved as drafts or scheduled through supported providers.

## Phase 6: Analytics and automation (Week 11-12)

- Metrics normalization.
- Scheduled metrics sync.
- Calendar.
- Weekly report.
- Topic discovery.
- Performance-based recommendations.
- Failure notifications.

Acceptance: dashboard shows available historical performance and recommendations.

## Dependency order

- Do not build platform publishing before content versioning and approval.
- Do not build writing-style learning before approved samples exist.
- Do not build performance recommendations before metrics collection exists.
- Do not build carousel automation before media storage and asset metadata exist.
- Do not add a dedicated queue before the DB-backed worker proves insufficient.

# Backend Design

## 1. Structure

```text
backend/
  app/
    main.py
    api/
      v1/
        routers/
    core/
      config.py
      security.py
      logging.py
      errors.py
    modules/
      ideas/
      research/
      projects/
      content/
      writing_profile/
      media/
      publishing/
      analytics/
    ai/
      providers/
      prompts/
      schemas/
      orchestrator.py
    integrations/
      research/
      cms/
      social/
      storage/
    jobs/
      models.py
      dispatcher.py
      worker.py
    db/
      models/
      repositories/
      session.py
  migrations/
  tests/
```

Use domain/service/repository separation where it adds clarity. Avoid excessive abstraction for simple CRUD.

## 2. API endpoint proposal

### Ideas
- `POST /api/v1/ideas`
- `GET /api/v1/ideas`
- `GET /api/v1/ideas/{idea_id}`
- `PATCH /api/v1/ideas/{idea_id}`
- `DELETE /api/v1/ideas/{idea_id}`

### Projects and research
- `POST /api/v1/projects`
- `GET /api/v1/projects`
- `GET /api/v1/projects/{project_id}`
- `POST /api/v1/projects/{project_id}/research`
- `GET /api/v1/projects/{project_id}/research`
- `PATCH /api/v1/projects/{project_id}/brief`

### Generation
- `POST /api/v1/projects/{project_id}/generate`
- `POST /api/v1/variants/{variant_id}/regenerate-section`
- `GET /api/v1/variants/{variant_id}`
- `PATCH /api/v1/variants/{variant_id}`
- `GET /api/v1/variants/{variant_id}/versions`
- `POST /api/v1/variants/{variant_id}/restore-version`

### Approval
- `POST /api/v1/variants/{variant_id}/approve`
- `POST /api/v1/variants/{variant_id}/request-changes`

### Media
- `POST /api/v1/media/upload-url`
- `POST /api/v1/media/complete-upload`
- `POST /api/v1/projects/{project_id}/media/generate`
- `GET /api/v1/projects/{project_id}/media`

### Publishing
- `GET /api/v1/destinations`
- `POST /api/v1/destinations`
- `POST /api/v1/publish-jobs`
- `GET /api/v1/publish-jobs/{job_id}`
- `POST /api/v1/publish-jobs/{job_id}/retry`
- `GET /api/v1/publications`

### Analytics
- `GET /api/v1/analytics/overview`
- `GET /api/v1/analytics/content/{variant_id}`
- `POST /api/v1/analytics/sync`

### Jobs
- `GET /api/v1/jobs/{job_id}`

## 3. Service boundaries

- `IdeaService`: validates and stores user input.
- `ResearchService`: orchestrates source adapters and claim extraction.
- `BriefService`: builds the master brief from research and owner input.
- `ContentGenerationService`: dispatches engine-specific generation.
- `QualityService`: evaluates claims, style, duplication, and completeness.
- `VersionService`: creates immutable content versions.
- `ApprovalService`: validates state and records approval.
- `PublishingService`: validates approval, creates job, dispatches adapter.
- `AnalyticsService`: normalizes provider metrics.
- `MediaService`: validates files and stores object references.

## 4. Provider interfaces

### LLM provider
Required methods:
- `generate_structured(prompt, schema, options)`
- `generate_text(prompt, options)`
- `estimate_usage(...)` where supported

Return normalized output:
- content
- provider
- model
- input/output token usage if available
- latency
- provider request ID
- finish reason

### Research provider
- `search(query)`
- `fetch_url(url)`
- `extract_metadata(url, content)`

### Publishing provider
Capabilities must be explicit:
- `create_draft`
- `publish`
- `schedule`
- `update`
- `fetch_publication`
- `fetch_metrics`

Unsupported methods must return a typed unsupported-capability result. Never silently simulate unsupported operations.

## 5. Job processing

Create a durable job table. Worker claims jobs using transactional row locking (for PostgreSQL, consider `FOR UPDATE SKIP LOCKED`).

Job fields should include:
- id
- type
- payload
- status
- attempts
- max_attempts
- run_after
- locked_at
- locked_by
- idempotency_key
- last_error
- created_at
- updated_at

Do not keep the only copy of job state in process memory.

## 6. Error handling

Classify errors:
- Validation error: no retry.
- Authentication/permission error: no automatic retry; request owner action.
- Rate limit: retry after provider guidance/Retry-After.
- Transient network/server error: exponential backoff.
- Unsupported capability: no retry.
- Unknown error: bounded retry, then failed state.

## 7. Testing

- Unit tests for services and state transitions.
- Contract tests for provider adapters using mocked HTTP.
- Integration tests against a disposable PostgreSQL database.
- Idempotency tests for publishing.
- Approval bypass tests.
- SSRF and upload validation tests.
- Prompt schema validation tests.

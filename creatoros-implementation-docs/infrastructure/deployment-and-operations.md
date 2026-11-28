# Infrastructure, Deployment, and Operations

## 1. Low-cost target topology

- Frontend: Cloudflare Pages or equivalent static hosting.
- API: FastAPI container on a reliable host.
- Worker: separate process/container using same image/codebase.
- Database: Supabase PostgreSQL.
- Object storage: Cloudflare R2.
- Scheduler: Supabase Cron or host scheduler.
- Logs: structured application logs.
- Secrets: hosting secret store and encrypted integration credentials.

A free sleeping web service is acceptable for a prototype, but not for reliable time-sensitive scheduled publishing.

## 2. Environments

- local
- staging
- production

Use separate credentials and database projects where practical. Do not use production publishing credentials in local tests.

## 3. Environment variables

Example names only; do not commit actual values.

```env
APP_ENV=
APP_SECRET_KEY=
DATABASE_URL=

SUPABASE_URL=
SUPABASE_ANON_KEY=
SUPABASE_SERVICE_ROLE_KEY=

R2_ACCOUNT_ID=
R2_ACCESS_KEY_ID=
R2_SECRET_ACCESS_KEY=
R2_BUCKET=
R2_PUBLIC_BASE_URL=

GEMINI_API_KEY=
OPENROUTER_API_KEY=

BUFFER_API_KEY=
DEVTO_API_KEY=
HASHNODE_TOKEN=
PAYLOAD_BASE_URL=
PAYLOAD_API_KEY=
GITHUB_TOKEN=
GITHUB_REPOSITORY=
```

Only configure providers that are actually enabled. Service-role and provider keys must never be exposed to the frontend.

## 4. Storage

Store originals and derived files separately:
- original uploaded image
- generated master image
- resized social variants
- carousel slide images
- exported PDF
- article featured image

Use immutable or versioned object keys. Persist MIME type, dimensions, size, checksum, and alt text.

## 5. Backups and recovery

- Export database regularly.
- Test database restoration.
- Keep source media in object storage.
- Keep application code and prompt templates in Git.
- Do not assume free-tier database backups exist.
- Document recovery steps and recovery point expectations.

## 6. Monitoring

Log:
- request ID
- job ID
- user ID
- provider
- model
- prompt version
- latency
- token usage when available
- destination
- external ID
- retry count
- error class

Never log credentials, full authorization headers, or sensitive personal data.

## 7. Cost controls

- Track per-generation model usage.
- Cache fetched URL content.
- Avoid regenerating full content for section edits.
- Apply rate limits to generation endpoints.
- Set maximum input and output sizes.
- Use smaller models for simple classification.
- Alert when free-tier quotas or provider limits are approached where usage data is available.

## 8. Security checklist

- [ ] HTTPS everywhere.
- [ ] Backend-only provider credentials.
- [ ] Least-privilege tokens.
- [ ] Encrypted secrets.
- [ ] SSRF protection on URL fetch.
- [ ] File size/MIME validation.
- [ ] Safe Markdown/HTML rendering.
- [ ] RLS or backend authorization.
- [ ] Rate limiting.
- [ ] Audit log for approval and publishing.
- [ ] Dependency updates and vulnerability checks.

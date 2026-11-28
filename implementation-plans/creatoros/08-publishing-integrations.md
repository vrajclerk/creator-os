# 08 - Publishing & External Integrations Plan

## 1. Objective

Implement explicit capability-driven publishing adapters (`PayloadCMSAdapter`, `BufferAdapter`, `DevToAdapter`, `GitHubPRAdapter`, `ManualExportAdapter`, and conditional `HashnodeAdapter`/`DailyDevAdapter`) with strict human-approval enforcement, idempotent `publish_jobs`, timeout reconciliation, and safe credential handling (`creatoros-implementation-docs/integrations/publishing-integrations.md`).

---

## 2. Existing Implementation Analysis

- **Repository Check**: No publishing adapters or Payload CMS codebase exist in `D:\AI Content Generator`.
- **External Portfolio Strategy (Locked Decision)**: The portfolio repository lives on the owner's GitHub and publishing must support **both** `PayloadCMSAdapter` (direct draft creation via Payload REST API + Lexical conversion) and `GitHubPRAdapter` (branch + commit + PR workflow). Payload version, collection slugs, and Lexical node schema will be verified against the owner's GitHub portfolio repo once the repository URL/access is provided prior to Phase 5 (`P0-03`).
- **External Platform Constraints Documented**:
  - **LinkedIn**: Direct LinkedIn API access is restricted; use **Buffer** GraphQL API (`https://api.buffer.com`) as initial scheduling route, plus manual export fallback.
  - **DEV.to / Forem**: Official REST API supports Markdown articles (`published: false` for drafts), tags (max 4), series, and canonical URL; verify exact current schema & rate limits prior to coding.
  - **Medium**: New integration tokens are deprecated/disallowed; provide **Manual Export** (Markdown/HTML + import-from-URL checklist).
  - **Hashnode**: GraphQL API may require an active Pro plan on the publication; keep optional behind entitlement verification.
  - **daily.dev**: Treat as discovery/feed first; Squad publishing conditional on account eligibility.
  - **GitHub**: Branch + commit + Pull Request workflow for Git-based portfolios; never push directly to `main`.

---

## 3. Required Changes

Create `backend/app/integrations/cms/`, `backend/app/integrations/social/`, and `backend/app/modules/publishing/` implementing the capability-driven `PublishingProvider` protocol, credential encryption, idempotent job execution, and remote-state reconciliation.

---

## 4. Proposed Implementation

### 4.1 Capability-Driven Provider Interface

```python
class ProviderCapabilities(BaseModel):
    create_draft: bool = False
    publish: bool = False
    schedule: bool = False
    update: bool = False
    fetch_publication: bool = False
    fetch_metrics: bool = False
    supports_carousel_pdf: bool = False

class PublishingProvider(Protocol):
    provider_key: str
    capabilities: ProviderCapabilities

    async def verify_connection(self) -> ConnectionCheckResult: ...
    async def create_draft(self, payload: PublishPayload) -> PublishResult: ...
    async def publish(self, payload: PublishPayload) -> PublishResult: ...
    async def schedule(self, payload: PublishPayload, scheduled_at: datetime) -> PublishResult: ...
    async def update(self, external_id: str, payload: PublishPayload) -> PublishResult: ...
    async def fetch_publication(self, external_id: str) -> RemotePublication | None: ...
    async def fetch_metrics(self, external_id: str) -> MetricsSnapshot | None: ...
```

- Calling an unsupported method raises `UnsupportedCapabilityError` immediately (`400`/`501`, no retry). Never silently fake success.

### 4.2 Adapter Implementation Strategy

1. **`PayloadCMSAdapter` (P0 — gated on external repo inspection)**:
   - Converts canonical Markdown -> Lexical JSON AST deterministically via `markdown-it-py` token walker (`paragraph`, `heading`, `list`, `code` block, `blockquote`, `link`, `upload`/image node).
   - Uploads featured/inline images to Payload `/api/media` first to obtain Payload media IDs.
   - Sends `POST /api/posts` with `_status: "draft"` by default; records Payload document ID and preview URL in `publication_records`.
   - *Verification Gate*: Inspect external portfolio repo's `Posts` collection fields, `Media` collection, and Lexical config first.
2. **`DevToAdapter` (P1)**:
   - Uses Forem REST API (`POST /api/articles`, `PUT /api/articles/{id}`, `GET /api/articles/{id}`) with `api-key` header.
   - Maps `title`, `body_markdown`, `published` (`false` for `create_draft`, `true` for `publish`), `tags` (max 4, sanitized lowercase alphanumeric), `canonical_url`, `main_image`.
   - Respects `429 Retry-After` and stores `id` + `url`.
3. **`BufferAdapter` (P1 — LinkedIn)**:
   - Uses Buffer GraphQL API (`https://api.buffer.com`) with Bearer API key.
   - `sync_channels`: fetches connected LinkedIn channel IDs into `publishing_destinations`.
   - Supports `schedule` / `create_draft` (idea/queue) subject to verified GraphQL mutations and current free-tier limits.
   - If carousel PDF is attached and Buffer's current API/plan does not support LinkedIn document attachments, surface `UnsupportedCapabilityError` with one-click PDF + caption manual export fallback!
4. **`GitHubPRAdapter` (P1/P2 — Alternative/Git Portfolio)**:
   - Uses GitHub REST API with fine-grained PAT (`contents: write`, `pull_requests: write` on single repo).
   - Creates branch `creatoros/{slug}-{short_id}`, commits Markdown + image assets, opens Pull Request targeting default branch. Never commits straight to `main`.
5. **`ManualExportAdapter` (P0/P1 — Medium, LinkedIn fallback, any platform)**:
   - Always available (`create_draft=False`, returns formatted Markdown, clean HTML, SEO metadata checklist, and canonical URL reminder via `GET /api/v1/variants/{id}/export`).
6. **`HashnodeAdapter` (P2 — Conditional)** & **`DailyDevAdapter` (Conditional)**:
   - Only implemented after verifying user's Hashnode Pro entitlement / daily.dev Squad API access.

### 4.3 Publishing Safeguards, Idempotency & Timeout Recovery

1. **Approval Pre-Check**: `PublishingService.enqueue_publish()` verifies `variant.status == 'approved'`, `variant.approved_version_id == variant.current_version_id`, and destination capability supports requested `action`.
2. **Idempotency & Payload Hash**: Client supplies `Idempotency-Key`; backend computes `payload_hash = sha256(canonical_json(payload))`. Re-submitting the same `Idempotency-Key` returns the existing `publish_jobs` record (or `409` if `payload_hash` differs).
3. **Timeout Ambiguity Reconciliation**: If an external `POST` times out or returns `502/504`, before creating a new post on retry, the worker calls `fetch_publication` / searches recent drafts by title/slug/canonical marker when supported. If found remotely, record `publication_records` instead of creating a duplicate.
4. **Post-Publish Immutability**: On success, mark `content_versions.is_immutable = True`, transition `content_variants.status = 'published'` (or `'scheduled'`), and write `publication_records` referencing exact `version_id`.

---

## 5. Files/Modules Expected to Be Created or Modified

- `backend/app/integrations/cms/{base.py,lexical_converter.py,payload_cms.py,github_pr.py}`
- `backend/app/integrations/social/{base.py,devto.py,buffer.py,hashnode.py,manual_export.py}`
- `backend/app/modules/publishing/{service.py,reconciler.py,schemas.py,router.py}`

---

## 6. API and Database Dependencies

- Depends on `publishing_destinations`, `publish_jobs`, `publication_records`, `content_variants`, `content_versions`, `approval_events`, and `media_assets` (`02-database-implementation.md`).
- Exposed via `/api/v1/destinations`, `/api/v1/publish-jobs`, `/api/v1/publications`, `/api/v1/calendar`, and `/api/v1/variants/{id}/export` (`03-backend-implementation.md`).

---

## 7. Security Considerations

- **Encrypted Credential Storage**: Encrypt API keys/tokens in `publishing_destinations.encrypted_credentials` using `Fernet` / AES-GCM; decrypt strictly in-memory inside the adapter factory.
- **Zero Token Logging**: Never log request headers (`Authorization`, `api-key`), decrypted tokens, or raw GraphQL auth payloads.
- **Least-Privilege Tokens**: GitHub fine-grained token scoped to single portfolio repo; Payload token scoped to draft posts/media only where possible.
- **Approval Bypass Prevention**: Re-check `approved_version_id` inside the worker transaction right before external HTTP dispatch.

---

## 8. Testing Requirements

- **Contract Tests (`respx` mocked HTTP)**:
  - DEV.to draft creation, publish, 429 `Retry-After` handling, and tag sanitization.
  - Payload CMS Markdown -> Lexical AST conversion across headings, code blocks, lists, links, and media nodes.
  - Buffer GraphQL query/mutation serialization and error parsing.
  - GitHub branch + commit + PR creation flow.
- **Idempotency & Approval Bypass Tests**:
  - Reject publish job creation for `draft` or `review` variants (`422`).
  - Reject publish if variant was edited after queuing (`approved_version_id` invalidated).
  - Verify duplicate `Idempotency-Key` returns same job without double-posting.
  - Simulate timeout + retry reconciliation finding existing remote draft.

---

## 9. Acceptance Criteria

- [ ] Every adapter accurately declares `ProviderCapabilities` and raises `UnsupportedCapabilityError` for unsupported actions.
- [ ] Manual Markdown/HTML export works for all variants even with zero external tokens configured.
- [ ] Approved DEV.to and (verified) Payload CMS drafts can be created idempotently with external ID and URL saved in `publication_records`.
- [ ] Retrying a failed or timed-out publish job never creates duplicate external publications.
- [ ] Provider credentials never appear in logs, DB plaintext columns, or API responses.

---

## 10. Implementation Dependencies

- **Depends on**: `02-database-implementation.md`, `03-backend-implementation.md`, `07-media-and-visual-generation.md`, and **external verification** of Payload CMS repo, Buffer API plan/schema, DEV.to API schema, and optional Hashnode Pro eligibility.
- **Blocks**: Phase 6 analytics sync (`sync_publication_metrics`).

# Publishing and External Integrations

## 1. Adapter architecture

All publishing providers implement a common interface but expose explicit capabilities.

```python
class PublishingProvider:
    capabilities = {
        "create_draft": False,
        "publish": False,
        "schedule": False,
        "update": False,
        "fetch_publication": False,
        "fetch_metrics": False,
    }

    async def create_draft(self, payload): ...
    async def publish(self, payload): ...
    async def schedule(self, payload, scheduled_at): ...
    async def fetch_publication(self, external_id): ...
    async def fetch_metrics(self, external_id): ...
```

Do not claim a capability merely because a generic interface contains the method.

## 2. Initial integration priority

| Provider | Initial priority | Strategy |
|---|---|---|
| Payload CMS | P0 if current portfolio uses it | Draft creation |
| Buffer | P1 | LinkedIn scheduling and available metrics |
| DEV.to | P1 | Draft creation, then publish |
| GitHub | P1/P2 | Branch + PR workflow for Git-based portfolio |
| Hashnode | P2 | Only after confirming Pro entitlement and API schema |
| Medium | Manual | Import/manual publishing for new integrations |
| daily.dev | Discovery first | Publishing only if account/destination eligible |
| Direct LinkedIn | Later | Requires approved product permissions |

## 3. Buffer

- API: GraphQL.
- Endpoint documented as `https://api.buffer.com`.
- Authentication: Buffer API key.
- Potential operations: channels, posts, scheduling, ideas, sent/scheduled post retrieval, metrics.
- Free plan and limits can change; verify current plan before relying on exact channel/post limits.
- API does not provide every social interaction capability, such as complete comment reading/replying.

Implementation:
1. Connect Buffer API key securely.
2. Fetch channels and store provider account references.
3. Map LinkedIn output to Buffer post input.
4. For carousel/document, verify current API support and channel constraints.
5. Schedule only approved version.
6. Store Buffer post ID and returned URL.
7. Sync supported metrics.

## 4. Payload CMS

Inspect the actual portfolio repository before implementation.

Known prior project context indicates Payload CMS and Lexical content were used, but repository state must be verified.

Adapter responsibilities:
1. Validate title, slug, excerpt, metadata.
2. Convert canonical Markdown into Lexical-compatible AST.
3. Upload featured image and inline media.
4. Create draft through Payload API.
5. Save CMS document ID and preview URL.
6. Publish only after explicit approval.

Do not ask the LLM to author Lexical AST directly.

## 5. DEV.to / Forem

- Official API uses an API key.
- Article payload supports title, body_markdown, published state, tags, and series fields, subject to current schema.
- Draft creation uses unpublished state.
- Verify current API documentation, rate limits, tag restrictions, and update semantics before coding.

Suggested adapter methods:
- create draft
- publish approved article
- fetch article details
- update article if API permits

## 6. Hashnode

- GraphQL API.
- Personal Access Token.
- Current access may require an active Pro plan on the publication, including API reads and mutations.
- Verify current plan entitlement, GraphQL schema, publication ID, and canonical URL support before implementing.
- Keep optional.

## 7. Medium

Current official policy says new integration tokens are not being issued and new API integrations are not allowed. Existing legacy tokens may continue to work.

For a new personal setup:
- generate a Medium-ready Markdown/HTML export
- provide a manual publishing checklist
- use import from portfolio URL where appropriate
- set canonical URL where supported
- do not implement browser automation or undocumented endpoints

## 8. daily.dev

Treat public API primarily as content discovery/feed access. Squad publishing is conditional on account and Squad eligibility. Verify current official documentation and entitlement before adding publishing.

## 9. GitHub

For Git-based portfolio:
1. Create a branch.
2. Write Markdown and assets to expected content paths.
3. Commit using the GitHub API.
4. Open a pull request.
5. Run repository validation/deployment checks.
6. Require owner review and merge.

Use a fine-grained token or GitHub App with minimum repository permissions. Never commit directly to production by default.

## 10. Common publishing safeguards

- Require approved content version.
- Persist external request payload hash.
- Use idempotency key.
- Store external IDs and URLs.
- Handle timeout ambiguity by checking remote state before retry.
- Respect rate limits and Retry-After.
- Keep provider-specific error codes.
- Never log tokens.
- Provide manual export fallback.

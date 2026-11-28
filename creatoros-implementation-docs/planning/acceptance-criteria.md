# MVP Acceptance Criteria and Definition of Done

## 1. Idea intake
- [ ] User can submit text, URL, or notes.
- [ ] Input type is persisted.
- [ ] Duplicate submission can be detected or warned.
- [ ] Project is created with stable ID.

## 2. Research
- [ ] Research run has durable status.
- [ ] Sources store URL, title, publisher, retrieval time, and extracted content/hash.
- [ ] Claims are stored independently.
- [ ] Claims can reference multiple sources.
- [ ] Unverified claims are visibly flagged.
- [ ] URL fetch has SSRF protection.

## 3. Master brief
- [ ] Brief follows a validated schema.
- [ ] Personal experience is user-supplied or null.
- [ ] Facts and opinions are distinguished.
- [ ] Source IDs are retained.
- [ ] User can edit and save the brief.

## 4. Content generation
- [ ] LinkedIn output follows LinkedIn schema.
- [ ] Portfolio output includes SEO metadata and Markdown.
- [ ] External output is adapted to selected platform.
- [ ] Each variant is independently editable.
- [ ] Section-level regeneration works.
- [ ] Prompt version and model are recorded.
- [ ] Existing versions are not overwritten.

## 5. Quality and approval
- [ ] Missing source references are flagged.
- [ ] Duplicate-content warnings are shown.
- [ ] Approval applies to an exact version.
- [ ] Editing after approval invalidates approval.
- [ ] API publishing rejects unapproved versions.

## 6. Media
- [ ] Original uploads are retained.
- [ ] MIME type and file size are validated.
- [ ] Dimensions and storage key are persisted.
- [ ] Preview variants do not overwrite originals.
- [ ] Carousel slides can be reordered and exported.

## 7. Publishing
- [ ] Destination capability is explicit.
- [ ] Publish job has unique idempotency key.
- [ ] Failed jobs retain error details.
- [ ] Timeout retry checks remote state when possible.
- [ ] Publication stores exact content version.
- [ ] Provider tokens never appear in logs or frontend.

## 8. Operations
- [ ] Migrations are reproducible.
- [ ] Unit and integration tests pass.
- [ ] Background jobs survive process restart.
- [ ] Structured logs include job IDs.
- [ ] Database backup/export process is documented.
- [ ] Environment variables are documented.

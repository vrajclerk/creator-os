# CreatorOS - IDE Implementation Documentation

## Purpose

CreatorOS is a personal AI-powered content operating system. It transforms one idea, URL, rough note, or selected trend into three distinct content products:

1. LinkedIn content.
2. Long-form articles for the owner's portfolio website.
3. Platform-adapted external articles (initially DEV.to; Hashnode optional; Medium manual; daily.dev discovery/eligible publishing only).

The system owns the source material, research, drafts, versions, assets, approvals, and publication history. External platforms are distribution destinations, not the source of truth.

## How to use this documentation

Read these documents in order before implementing:

1. `product-requirements.md`
2. `architecture/system-architecture.md`
3. `architecture/architecture-diagrams.md`
4. `database/data-model.md`
5. `backend/backend-design.md`
6. `ai-content/content-generation-design.md`
7. `frontend/frontend-design.md`
8. `integrations/publishing-integrations.md`
9. `infrastructure/deployment-and-operations.md`
10. `planning/implementation-roadmap.md`
11. `planning/acceptance-criteria.md`

`architecture/architecture-reference.md` is the separate architecture reference requested by the product owner. It consolidates the architecture, diagrams, data flow, technology decisions, security, deployment, and key trade-offs.

## Instructions for the IDE coding agent

- Treat these documents as the product and architecture baseline.
- Do not start by implementing every feature. Follow the phased roadmap.
- Inspect the existing repository before changing it. Preserve working conventions and avoid unnecessary rewrites.
- If the repository already contains a portfolio integration, inspect it and reuse it. The known portfolio implementation has used Payload CMS and Lexical content. Verify the current repository rather than assuming it is unchanged.
- Do not invent API capabilities. For every external integration, verify the current official API documentation before implementation.
- Build a modular monolith, not microservices.
- Keep provider-specific code behind interfaces/adapters.
- Keep AI-generated content in the application's database before publishing.
- Human approval is mandatory before public publishing.
- Never fabricate personal experiences, quotes, metrics, sources, or technical claims.
- Use migrations for schema changes and tests for business logic.
- Store secrets server-side. Never expose API keys in the frontend.
- Keep all timestamps in UTC.
- Use idempotency and durable job records for publishing operations.

## Initial product scope

The first usable release must support:

- Idea submission.
- Research brief and source storage.
- Master content brief.
- LinkedIn, portfolio, and external article generation.
- Independent editing and version history.
- Draft/review/approved lifecycle.
- Basic media attachments.
- Manual publishing export.
- DEV.to draft integration only after the API is verified.
- Portfolio CMS draft integration only after inspecting the current CMS.

## Explicitly out of scope for the first release

- Multi-tenant SaaS billing.
- Autonomous public publishing without approval.
- Fine-tuning a model.
- Microservices.
- Browser automation of ChatGPT.
- Direct LinkedIn API integration as a hard dependency.
- Full competitor scraping.
- Guaranteed analytics access from every platform.

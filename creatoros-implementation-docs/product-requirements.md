# Product Requirements Document

## 1. Product summary

CreatorOS is a personal content operating system for a software developer who wants to consistently publish authentic technical content across professional and developer channels with minimal repetitive work.

### Core promise

One idea -> research -> one evidence-backed master brief -> three native content formats -> human review -> publishing -> performance feedback.

## 2. Product goals

1. Reduce repeated research and rewriting.
2. Preserve the owner's authentic writing voice and experience level.
3. Produce platform-native content rather than identical copies.
4. Maintain a searchable, versioned content library.
5. Keep claims traceable to supporting sources.
6. Keep the owner in control of final approval and publishing.
7. Minimize recurring costs and operational maintenance.

## 3. User profile and editorial positioning

Initial product is single-user and personal-use-first.

The owner is a full-stack developer with roughly 1.5 years of professional experience and wants to build a credible technical presence through genuine experiences, lessons, mistakes, observations, and researched explanations.

Editorial guardrails:

- Do not position the author as a senior engineer or universal authority.
- Prefer "here is what I experienced/learned" over "here is what everyone must do".
- Never turn researched facts into first-person experience.
- Distinguish personal experience, researched fact, opinion, and hypothesis.
- Avoid fake vulnerability, generic motivation, corporate buzzwords, exaggerated claims, and engagement bait.
- Do not mention years of experience unless it materially strengthens the story.

Preferred topic areas include full-stack development, backend engineering, AWS/cloud infrastructure, AI-assisted development, developer productivity, automation, debugging, and system design.

## 4. Primary user stories

### Idea and research
- As the owner, I can submit a topic, rough note, URL, or trend.
- I can see whether an idea is strong enough to publish and why.
- I can inspect research sources and the claims they support.
- I can edit the master brief before content generation.

### Content generation
- I can generate LinkedIn, portfolio, and external content independently.
- I can regenerate one section without regenerating the entire asset.
- I can compare variations and preserve previous versions.
- I can attach images, diagrams, and carousel slides.

### Review and approval
- I can edit each output independently.
- I can see unresolved claims and quality warnings.
- I can approve or reject a specific content variant.
- I can schedule/publish only approved content.

### Content library
- I can search prior ideas, drafts, published content, and sources.
- I can see which content variants came from the same project.
- I can detect exact and semantic duplication.
- I can retrieve approved writing samples to guide future generation.

### Analytics
- I can record or retrieve available performance metrics.
- I can compare performance by topic, format, hook, and destination.
- I can receive recommendations based on historical performance without optimizing only for vanity metrics.

## 5. Content products

### A. LinkedIn
Output may be one of:
- Text-only post.
- Single-image post.
- Document/carousel post.

Generation package:
- Idea verdict.
- Experience-appropriate positioning.
- Recommended format and rationale.
- Final caption.
- Visual/carousel content when applicable.
- Three alternative hooks.
- Three to five relevant hashtags only when useful.
- Credibility and technical accuracy concerns.

Carousel requirements:
- Usually 5-8 slides.
- Slide 1 creates curiosity without clickbait.
- Middle slides provide real value.
- Final slide has a memorable takeaway/checklist.
- Keep on-slide text concise.
- Caption complements, not duplicates, the carousel.

### B. Portfolio blog
- SEO title and metadata.
- Introduction and problem statement.
- Structured headings.
- Detailed explanation and code/examples when relevant.
- Trade-offs and common mistakes.
- Conclusion and practical takeaway.
- Internal-link suggestions.
- Featured image/illustrations.
- Markdown as canonical editable format.
- CMS-specific conversion performed by an adapter.

### C. External articles
Initial priorities:
1. DEV.to.
2. Hashnode if current API access and pricing are acceptable.
3. Medium via manual publishing/import unless the account already has a valid legacy API token.
4. daily.dev primarily for discovery; publishing only if the account and destination are eligible under current official capabilities.

Each external version must be adapted to audience, format, title, tags, metadata, and canonical URL rules.

## 6. Non-functional requirements

- Personal-use scale; modular monolith.
- Reliable background job processing.
- Durable job status and error records.
- Idempotent publishing.
- Versioned prompts and content.
- Server-side secret storage.
- Upload validation and SSRF protection.
- Backups/export strategy.
- Accessible, responsive dashboard.
- Provider abstraction to avoid vendor lock-in.
- Cost visibility for AI usage where provider data is available.

## 7. Success measures

Initial:
- One idea can produce all three outputs.
- Every generated output can be edited independently.
- All factual research claims have traceable sources or explicit warnings.
- No public publishing can happen without approval.
- Existing content is not overwritten by regeneration.
- A failed publishing attempt can be safely retried without duplicate publication.

Later:
- Reduce time from idea to approved content.
- Improve consistency of publishing cadence.
- Improve portfolio traffic and meaningful developer engagement.
- Identify topics and formats that perform well.

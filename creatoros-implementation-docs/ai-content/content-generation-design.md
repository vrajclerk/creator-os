# AI and Content Generation Design

## 1. Principle

One research-backed master brief feeds three independent content engines. Do not generate one article and mechanically shorten it into the other formats.

## 2. Master brief schema

```json
{
  "topic": "string",
  "angle": "string",
  "audience": ["string"],
  "content_objective": "educate|story|opinion|discussion",
  "technical_depth": "beginner|intermediate|advanced",
  "key_insights": ["string"],
  "verified_facts": [
    {
      "claim": "string",
      "source_ids": ["uuid"],
      "confidence": 0.0
    }
  ],
  "opinions": ["string"],
  "personal_experience": {
    "provided_by_user": true,
    "details": "string|null"
  },
  "limitations": ["string"],
  "keywords": ["string"],
  "internal_link_candidates": ["string"],
  "source_ids": ["uuid"]
}
```

Never allow the model to invent the personal experience field. It must be sourced from user-provided input or left null.

## 3. Research pipeline

1. Normalize the input.
2. Detect URL, idea, notes, or trend input.
3. Search relevant primary sources.
4. Fetch and extract source metadata.
5. Store source content/hash and retrieval time.
6. Extract atomic claims.
7. Link claims to sources.
8. Classify each claim:
   - verified
   - partially_verified
   - opinion
   - personal_experience
   - unverified
9. Generate the master brief.
10. Present unresolved claims for human review.

Prefer official documentation for product/API/technical claims. Use community discussions as contextual evidence, not as sole proof of technical behavior.

## 4. LinkedIn engine

Required output:
- idea verdict and rationale
- positioning appropriate to owner's experience
- exactly one primary format: text, single image, carousel/document
- core message
- target reader
- hook
- final caption
- optional visual specification
- 3 alternative hooks
- 3-5 relevant hashtags only when useful
- credibility/technical accuracy warnings

Tone:
- authentic, conversational, developer-to-developer
- short paragraphs and intentional whitespace
- concrete story/example where supplied
- practical takeaway
- natural CTA

Avoid:
- fake authority
- generic inspiration
- corporate buzzwords
- engagement bait
- excessive emojis
- unsupported first-person claims

Carousel:
- normally 5-8 slides
- concise slide copy
- opening creates curiosity without clickbait
- middle slides deliver actual value
- final slide contains a saveable takeaway
- caption must complement slides rather than duplicate them

## 5. Portfolio article engine

Output:
- title
- slug
- excerpt
- SEO title
- meta description
- category and tags
- Markdown body
- featured image brief
- internal-link suggestions
- canonical URL (usually portfolio URL for original article)

Structure:
- introduction/problem
- context
- technical explanation
- implementation/code examples where relevant
- trade-offs
- common mistakes
- practical recommendations
- conclusion

Markdown is canonical. CMS conversion belongs in the publishing adapter.

## 6. External article engine

Generate an independent adaptation from both the master brief and the approved portfolio article.

Platform rules:
- DEV.to: practical tutorial, Markdown, code, tags, concise introduction.
- Hashnode: technically deep developer article; use canonical metadata when supported.
- Medium: broader narrative and accessible explanation; manual workflow for new API integrations.
- daily.dev: discovery/community channel; do not assume general article publishing API access.

Do not blindly duplicate the portfolio article. Keep a clear new audience angle and add platform-specific value.

## 7. Quality checks

Implement deterministic checks first, model-based evaluation second.

Deterministic:
- required fields exist
- metadata lengths and tag limits
- Markdown parses
- source references resolve
- no empty sections
- no unsupported publishing capability
- duplicate exact hash
- content length constraints

Model-based:
- factual support
- voice consistency
- audience relevance
- technical clarity
- platform-native quality
- originality relative to prior content
- CTA naturalness

A score is advisory. It must not replace human approval.

## 8. Prompt management

Store prompts as versioned templates:
- prompt key
- version
- system instructions
- user template
- output schema version
- active flag
- created_at

Record prompt version and model with every generation.

Do not hardcode all prompts inside route handlers.

## 9. Writing-style learning

Initial approach:
- structured writing profile
- approved writing samples
- retrieval of 3-5 relevant samples
- user edits and feedback
- proposed profile changes requiring owner approval

Do not fine-tune a model in the MVP.

## 10. Cost control

- Reuse one research run across all formats.
- Cache source extraction by normalized URL/content hash.
- Generate only requested variants.
- Regenerate sections rather than whole documents.
- Use smaller/cheaper models for classification and metadata.
- Use stronger models only for research synthesis or final editorial work.
- Record token usage and estimated costs when provider reports usage.

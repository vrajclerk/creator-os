# 05 - AI & Content Generation Engine Plan

## 1. Objective

Implement the provider-agnostic AI orchestration layer, versioned prompt management, Master Brief synthesis, three independent platform-native content engines (LinkedIn, Portfolio, External), section-level regeneration, deterministic + model-based quality gates, and writing-style retrieval (`creatoros-implementation-docs/ai-content/content-generation-design.md`).

---

## 2. Existing Implementation Analysis

- No AI integration, prompt templates, or LLM adapters exist in `D:\AI Content Generator`.
- `content-generation-design.md` specifies:
  - One research-backed Master Brief feeds three independent engines (never shrinking one article mechanically).
  - Strict separation of `verified_facts`, `opinions`, and `personal_experience` (never fabricated).
  - Provider abstraction starting with Gemini, plus OpenAI-compatible/OpenRouter and Ollama.
  - Deterministic quality checks first, advisory model-based scoring second.
  - Versioned `prompt_templates` and retrieval-based writing-style learning (`writing_profiles` + 3-5 `writing_samples` via `pgvector`).

---

## 3. Required Changes

Build `backend/app/ai/` and `backend/app/modules/content/` with clean provider protocols, Pydantic structured output schemas, seeded immutable prompt templates, deterministic + LLM quality evaluation, and `pgvector`-backed sample/duplicate retrieval.

---

## 4. Proposed Implementation

### 4.1 AI Provider Abstraction (`backend/app/ai/providers/`)

```python
class LLMProvider(Protocol):
    provider_name: str

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[BaseModel],
        model: str,
        temperature: float = 0.4,
        max_tokens: int = 4096,
    ) -> StructuredLLMResult: ...

    async def generate_text(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model: str,
        temperature: float = 0.5,
        max_tokens: int = 4096,
    ) -> TextLLMResult: ...

    async def embed_text(self, *, texts: list[str], model: str) -> list[list[float]]: ...
```

- **Concrete Providers**:
  1. `GeminiProvider` (Primary): Uses official `google-genai` SDK with JSON schema structured output (`response_schema`), capturing `usage_metadata` (input/output tokens), latency, and model ID.
  2. `OpenAICompatibleProvider` (Secondary/Fallback): Covers OpenRouter or OpenAI-compatible APIs via `httpx` JSON mode + Pydantic validation.
  3. `OllamaProvider` (Local Dev/Offline): Local HTTP API (`OLLAMA_BASE_URL`) for zero-cost local experimentation.
  4. `MockLLMProvider` (Tests): Deterministic fixture provider for CI without API keys.
- **Model Tier Routing**:
  - `fast` tier (e.g., Gemini Flash / Lite): Claim extraction, classification, metadata/tags, deterministic fallback checks.
  - `standard` / `editorial` tier (e.g., Gemini Flash / Pro): Master Brief synthesis, LinkedIn/Portfolio/External generation, section regeneration, model-based critique.

### 4.2 Versioned Prompt Management (`backend/app/ai/prompts/`)

- Prompts are stored in `prompt_templates` (seeded via idempotent CLI/migration seed from YAML/Markdown files under `backend/app/ai/prompts/seeds/` so they are version-controlled in Git AND traceable in DB).
- Required prompt keys:
  - `research.extract_claims.v1`
  - `brief.master_brief.v1`
  - `engine.linkedin_package.v1`
  - `engine.portfolio_article.v1`
  - `engine.external_adaptation.v1`
  - `engine.regenerate_section.v1`
  - `quality.editorial_review.v1`
  - `media.image_prompt.v1`
- Every `content_versions` record stores `prompt_template_id`, `model_provider`, `model_name`, and `token_usage`.

### 4.3 Master Brief & Three Independent Engines

1. **Master Brief Builder (`BriefService`)**:
   - Consumes `research_sources` + `verified_claims` + user's `personal_experience` note.
   - Produces validated `MasterBriefSchema` JSON stored in `content_projects.master_brief`.
   - Enforces guardrail: if `project.personal_experience` is empty/null, `master_brief.personal_experience = {"provided_by_user": false, "details": null}`.
2. **LinkedIn Engine (`LinkedInEngine`)**:
   - Uses `MasterBrief` + `WritingProfile` + top 3-5 approved LinkedIn `writing_samples`.
   - Emits `LinkedInPackageSchema`: `idea_verdict`, `experience_positioning`, `recommended_format` (`text` | `single_image` | `carousel`), `core_message`, `target_reader`, `hook`, `alternative_hooks` (3), `caption_markdown`, `hashtags` (0-5), `visual_spec` (including 5-8 `slides` if carousel), `credibility_warnings`.
3. **Portfolio Blog Engine (`PortfolioEngine`)**:
   - Emits `PortfolioArticleSchema`: `title`, `slug`, `excerpt`, `seo_title`, `meta_description`, `category`, `tags`, `body_markdown`, `featured_image_brief`, `internal_link_candidates`.
   - Canonical Markdown only; never outputs Lexical JSON.
4. **External Adaptation Engine (`ExternalEngine`)**:
   - Inputs: `MasterBrief` + target platform (`devto` | `hashnode` | `medium` | `dailydotdev`) + optional approved Portfolio article (for fresh-angle differentiation rather than copy-paste).
   - Enforces platform constraints (e.g., DEV.to max 4 lowercase alphanumeric tags, canonical URL pointing to Portfolio if published).
5. **Section-Level Regeneration**:
   - Accepts `variant_id`, `section_key` (e.g., `hook`, `slides[2]`, `introduction`, `trade_offs`, `seo_metadata`), and `instruction`.
   - Replaces only the targeted Markdown heading/section or structured metadata field, creating a new `content_versions` row (`created_by='ai'`) without regenerating unrelated variants.

### 4.4 Two-Stage Quality Gates (`QualityService`)

1. **Deterministic Checks (Always run, zero LLM cost)**:
   - Required schema fields & non-empty sections check.
   - Platform limits: LinkedIn caption <= 3000 chars, <= 5 hashtags; DEV.to <= 4 tags; SEO title <= 60-70 chars, meta description <= 160 chars.
   - Markdown syntax/AST parse validation (using `markdown-it-py`).
   - Source/claim traceability: flag claims referenced in draft without supporting `research_sources` or still marked `unverified`.
   - Authenticity regex/heuristic check: flag prohibited buzzwords from `writing_profile.avoid_phrases` or unprompted first-person experience phrases ("In my 10 years...", "As a senior architect...") when `personal_experience.provided_by_user == false`.
   - Exact duplicate check via `content_hash` (SHA-256) against existing `content_variants`.
2. **Model-Based Advisory Checks + Semantic Duplicate Check**:
   - Cosine similarity search over `content_variants.embedding` (`pgvector`) flagging near-duplicates (> 0.85 similarity).
   - Advisory editorial rubric (`factual_support`, `voice_consistency`, `audience_relevance`, `technical_clarity`, `platform_native_quality`, `cta_naturalness`) yielding 0-100 `quality_score` + `quality_warnings`.

### 4.5 Writing-Style Learning (`WritingProfileService`)

- Stores owner profile (1.5 yrs full-stack developer positioning, authentic "what I learned/built/debugged" voice).
- Embeds approved `writing_samples` using `LLMProvider.embed_text()` and retrieves top-K (`k=4`) relevant samples via `pgvector` cosine distance filtered by `platform`.
- Periodic/manual analysis of `content_feedback` + human edit diffs creates `pending_proposals` on `writing_profiles` requiring explicit owner approval before updating rules.

---

## 5. Files/Modules Expected to Be Created or Modified

- `backend/app/ai/providers/{base.py,gemini.py,openai_compat.py,ollama.py,mock.py}`
- `backend/app/ai/schemas/{brief.py,linkedin.py,portfolio.py,external.py,quality.py}`
- `backend/app/ai/prompts/{loader.py,seeds/*.yaml}`
- `backend/app/ai/orchestrator.py`
- `backend/app/modules/content/{service.py,version_service.py,quality_service.py,approval_service.py,section_editor.py}`
- `backend/app/modules/writing_profile/{service.py,router.py}`

---

## 6. API and Database Dependencies

- Depends on `prompt_templates`, `content_projects`, `content_variants`, `content_versions`, `writing_profiles`, `writing_samples`, `content_feedback`, and `jobs` (`02-database-implementation.md`).
- Triggered asynchronously via `jobs` (`generate_master_brief`, `generate_*_variant`, `regenerate_section`).

---

## 7. Security Considerations

- **Prompt Injection Defense**: Wrap untrusted external URL text and user-submitted notes inside clear XML/delimiter boundaries and enforce Pydantic schema validation on all structured LLM outputs; never execute code or shell commands from LLM output.
- **Cost & Token Guardrails**: Enforce input truncation limits per source, per-project generation budgets, and log token usage per `job_id`.
- **Key Isolation**: `GEMINI_API_KEY` and `OPENROUTER_API_KEY` loaded strictly in backend `Settings`.

---

## 8. Testing Requirements

- **Schema & Prompt Contract Tests**: Validate sample LLM JSON fixtures against `MasterBriefSchema`, `LinkedInPackageSchema`, `PortfolioArticleSchema`, and `ExternalArticleSchema`.
- **Deterministic Quality Tests**: Verify buzzword detection, unverified-claim warning, fabricated first-person guard, DEV.to tag count enforcement, and exact duplicate `content_hash` detection.
- **Section Regen & Versioning Tests**: Verify regenerating a LinkedIn hook preserves Portfolio content and increments `content_versions` without overwriting prior versions.

---

## 9. Acceptance Criteria

- [ ] One Master Brief generates distinct, schema-valid LinkedIn, Portfolio, and External variants.
- [ ] `personal_experience` is never invented by the AI when omitted by the user.
- [ ] Every generated version records `prompt_template_id`, `model_provider`, `model_name`, and token usage.
- [ ] Deterministic quality checks run automatically after generation and surface clear warnings.
- [ ] Section regeneration updates only the target section and creates a new immutable version.

---

## 10. Implementation Dependencies

- **Depends on**: `02-database-implementation.md`, `03-backend-implementation.md`, `06-research-engine.md` (for sources & claims feeding Master Brief).
- **Blocks**: Phase 2 acceptance and Phase 4 personalization.

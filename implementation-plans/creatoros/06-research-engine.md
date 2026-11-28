# 06 - Research & Claim Verification Engine Plan

## 1. Objective

Design and implement the research ingestion, SSRF-hardened web extraction, source caching, atomic claim extraction, multi-source claim linking, and claim classification pipeline (`creatoros-implementation-docs/ai-content/content-generation-design.md` §3 & `product-requirements.md` §4).

---

## 2. Existing Implementation Analysis

- No research adapters, web fetchers, search connectors, or claim models exist in `D:\AI Content Generator`.
- Key requirements from docs:
  - Support multiple input types (`idea`, `url`, `notes`, `trend`, `existing_content`).
  - Prefer primary/official documentation over random commentary.
  - Cache fetched URLs by normalized URL and content hash to minimize cost and latency.
  - Extract atomic claims, link each claim to one or more `research_sources` via `claim_sources`, and classify as `verified`, `partially_verified`, `opinion`, `personal_experience`, or `unverified`.
  - Enforce strict SSRF protection on all URL fetches.

---

## 3. Required Changes

Create `backend/app/integrations/research/` (search provider adapters, RSS/feed reader, SSRF-safe URL fetcher, content extractor) and `backend/app/modules/research/` (orchestration, caching, claim extraction, and human verification endpoints).

---

## 4. Proposed Implementation

### 4.1 Research Provider Interface (`backend/app/integrations/research/`)

```python
class SearchProvider(Protocol):
    async def search(self, query: str, max_results: int = 8) -> list[SearchResult]: ...

class URLFetcher(Protocol):
    async def fetch(self, url: str) -> FetchedDocument: ...
```

- **Search Providers (Locked Recommended Strategy)**:
  - **Default**: Free/no-key `DuckDuckGoSearchAdapter` + `RSSFeedAdapter` + direct `SafeHTTPFetcher` URL ingestion (zero paid search API keys required).
  - **Optional Upgrade**: `TavilySearchAdapter` / `BraveSearchAdapter` remain pluggable behind `SearchProvider` via `RESEARCH_SEARCH_PROVIDER`.
- **SSRF-Hardened `SafeHTTPFetcher`**:
  1. Parse URL with `urllib.parse`: allow **only** `http` and `https` schemes; reject credentials in URL (`user:pass@host`).
  2. Resolve hostname via `socket.getaddrinfo()` and reject any IP matching `ipaddress.ip_address(ip).is_private | is_loopback | is_link_local | is_multicast | is_reserved | is_unspecified` (covers `127.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `169.254.169.254`, `::1`, `fc00::/7`, `fe80::/10`).
  3. Pin connection to the validated IP (or re-validate before connect) and disable automatic redirects (`follow_redirects=False`), manually following up to 3 redirects with full SSRF re-validation on every `Location` hop.
  4. Enforce strict timeouts (`connect=5s`, `read=15s`), max response size (`2 MB`), and allowed content types (`text/html`, `text/plain`, `text/markdown`, `application/json`, `application/xml`, `application/rss+xml`).
- **Content Extraction & Reliability Categorization**:
  - Extract clean text, title, author/publisher, and published date using `trafilatura` (or `beautifulsoup4` + `lxml` fallback).
  - Normalize URLs (strip tracking params like `utm_*`, `ref`, fragment; lowercase scheme/host) and compute SHA-256 `content_hash`.
  - Categorize `reliability_category` using domain heuristics + metadata (`official_docs`, `engineering_blog`, `paper`, `community`, `news`, `user_note`, `unknown`).

### 4.2 Research & Claim Pipeline (`backend/app/modules/research/service.py`)

1. **Cache Lookup**: Check `research_sources` for recent (`retrieved_at > NOW() - 7 days`) matching `normalized_url` to avoid redundant network fetches and extraction costs.
2. **Source Collection**:
   - If idea `input_type == 'url'`, fetch that primary URL first.
   - Run configured `SearchProvider` queries derived from project `topic` and user `notes` (respecting domain preferences for official docs).
   - Persist `research_sources` rows.
3. **Atomic Claim Extraction**:
   - Pass extracted source chunks (with source UUID labels) to `LLMProvider.generate_structured(..., model_tier='fast')` to extract atomic claims and link them to supporting/contradicting source indices.
   - Validate all returned `source_id` references exist in the current `research_run` (discard or mark `unverified` if invalid).
4. **Claim Classification Rules**:
   - `verified`: Supported by >= 1 `official_docs` / `paper` source or >= 2 independent reliable sources without contradiction.
   - `partially_verified`: Supported only by `community` / single non-authoritative source, or conflicting details exist.
   - `opinion`: Normative/subjective statement.
   - `personal_experience`: Only when traced to user's own `notes` / `personal_experience` input.
   - `unverified`: No valid supporting source found.
5. **Human Review Integration**:
   - `PATCH /api/v1/claims/{claim_id}` lets the owner mark `human_verified=True`, reclassify, attach a manually added source (`POST /api/v1/projects/{id}/sources`), or drop an unsupported claim before Master Brief / publishing.

---

## 5. Files/Modules Expected to Be Created or Modified

- `backend/app/integrations/research/{base.py,ssrf.py,fetcher.py,extractor.py,search_providers.py,rss.py}`
- `backend/app/modules/research/{service.py,claim_extractor.py,schemas.py,router.py}`

---

## 6. API and Database Dependencies

- Uses `research_runs`, `research_sources`, `verified_claims`, `claim_sources`, and `jobs` (`02-database-implementation.md`).
- Exposes `POST/GET /projects/{id}/research`, `GET /projects/{id}/claims`, `POST /projects/{id}/sources`, and `PATCH /claims/{claim_id}` (`03-backend-implementation.md`).

---

## 7. Security Considerations

- **SSRF Mitigation**: Mandatory IP/CIDR validation pre-connect and on every HTTP redirect hop; block DNS rebinding via resolved-IP validation.
- **DoS via Huge Pages / Slowloris**: Stream-read responses up to `2 MB` max and enforce total job timeout.
- **Untrusted Content Sanitization**: Strip scripts/styles during HTML extraction; never render raw fetched HTML in the React frontend.

---

## 8. Testing Requirements

- **SSRF Unit Tests (Critical)**: Test blocking of `http://127.0.0.1`, `http://localhost`, `http://169.254.169.254/latest/meta-data/`, `http://10.0.0.1`, `http://[::1]`, `file:///etc/passwd`, `ftp://...`, and HTTP 302 redirect from public URL -> `127.0.0.1`.
- **URL Normalization & Cache Tests**: Verify `utm_source` stripping and cache hit behavior on repeated URLs.
- **Claim Linking Tests**: Verify invalid hallucinated `source_id` from mocked LLM output is rejected/downgraded to `unverified`.

---

## 9. Acceptance Criteria

- [ ] Research run executes asynchronously as a durable job and persists `research_sources`, `verified_claims`, and `claim_sources`.
- [ ] All SSRF test vectors (loopback, RFC1918, metadata IP, IPv6 loopback, non-HTTP schemes, malicious redirects) are blocked with unit test proof.
- [ ] Unverified claims are clearly flagged and surfaced in both Research view and Content Studio approval gate.
- [ ] Duplicate URLs reuse cached extractions within TTL.

---

## 10. Implementation Dependencies

- **Depends on**: `02-database-implementation.md`, `03-backend-implementation.md`, `05-ai-content-engine.md` (`LLMProvider`).
- **Blocks**: Master Brief generation in Phase 1/Phase 2.

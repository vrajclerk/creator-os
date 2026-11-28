"""SSRF-safe HTTP fetcher, HTML extractor, and pluggable search providers."""

import hashlib
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Protocol
from urllib.parse import urljoin, urlparse

import httpx

from app.core.errors import SSRFBlockedError, TransientProviderError, ValidationAppError
from app.integrations.research.ssrf import ResolverFn, default_dns_resolver, normalize_url, validate_public_url

_ALLOWED_CONTENT_TYPES = (
    "text/html",
    "text/plain",
    "text/markdown",
    "application/xhtml+xml",
    "application/json",
    "application/xml",
    "application/rss+xml",
    "application/atom+xml",
)


@dataclass(frozen=True, slots=True)
class FetchedDocument:
    url: str
    normalized_url: str
    title: str | None
    publisher: str | None
    extracted_text: str
    content_hash: str
    reliability_category: str


@dataclass(frozen=True, slots=True)
class SearchResult:
    url: str
    title: str
    snippet: str


class _SimpleHTMLTextExtractor(HTMLParser):
    """Zero-dependency HTML text & title extractor fallback."""

    def __init__(self) -> None:
        super().__init__()
        self._skip_depth = 0
        self._in_title = False
        self.title_parts: list[str] = []
        self.text_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lower = tag.lower()
        if lower in {"script", "style", "noscript", "svg"}:
            self._skip_depth += 1
        elif lower == "title":
            self._in_title = True

    def handle_endtag(self, tag: str) -> None:
        lower = tag.lower()
        if lower in {"script", "style", "noscript", "svg"} and self._skip_depth > 0:
            self._skip_depth -= 1
        elif lower == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        stripped = data.strip()
        if not stripped:
            return
        if self._in_title:
            self.title_parts.append(stripped)
        elif self._skip_depth == 0:
            self.text_parts.append(stripped)


def extract_text_from_html(html: str) -> tuple[str | None, str]:
    """Extract readable text using trafilatura if installed, else built-in HTMLParser."""
    try:
        import trafilatura  # type: ignore[import-untyped]

        extracted = trafilatura.extract(html, include_comments=False, include_tables=True)
        meta = trafilatura.extract_metadata(html)
        title = getattr(meta, "title", None) if meta else None
        if extracted:
            return title, extracted.strip()
    except ImportError:
        pass

    parser = _SimpleHTMLTextExtractor()
    parser.feed(html)
    title = " ".join(parser.title_parts).strip() or None
    text = re.sub(r"\s+", " ", " ".join(parser.text_parts)).strip()
    return title, text


def classify_reliability(url: str) -> str:
    """Heuristically classify source reliability from domain/path."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    path = parsed.path.lower()
    if host.startswith("docs.") or "/docs/" in path or host in {
        "fastapi.tiangolo.com",
        "www.postgresql.org",
        "docs.python.org",
        "react.dev",
        "developer.mozilla.org",
        "docs.github.com",
    }:
        return "official_docs"
    if host in {"arxiv.org", "dl.acm.org", "ieee.org"}:
        return "paper"
    if host in {"news.ycombinator.com", "www.reddit.com", "reddit.com", "stackoverflow.com", "dev.to"}:
        return "community"
    if "engineering" in host or "blog" in host:
        return "engineering_blog"
    return "unknown"


class SafeHTTPFetcher:
    """Fetch public web pages safely with redirect re-validation and size limits."""

    def __init__(
        self,
        *,
        max_bytes: int = 2_097_152,
        max_redirects: int = 3,
        resolver: ResolverFn = default_dns_resolver,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._max_bytes = max_bytes
        self._max_redirects = max_redirects
        self._resolver = resolver
        self._client = http_client

    async def fetch(self, url: str) -> FetchedDocument:
        current_url = validate_public_url(url, resolver=self._resolver)
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(
            timeout=httpx.Timeout(connect=5.0, read=15.0, write=5.0, pool=5.0),
            follow_redirects=False,
        )
        try:
            response: httpx.Response | None = None
            for _ in range(self._max_redirects + 1):
                try:
                    response = await client.get(
                        current_url,
                        headers={"User-Agent": "CreatorOS-ResearchBot/1.0"},
                    )
                except httpx.HTTPError as exc:
                    raise TransientProviderError(f"Failed fetching {current_url}: {exc}") from exc

                if response.status_code in {301, 302, 303, 307, 308}:
                    location = response.headers.get("Location")
                    if not location:
                        raise ValidationAppError("Redirect missing Location header.")
                    next_url = urljoin(current_url, location)
                    current_url = validate_public_url(next_url, resolver=self._resolver)
                    continue
                break
            else:
                raise SSRFBlockedError("Exceeded maximum redirect hops.")

            assert response is not None
            if response.status_code >= 400:
                raise ValidationAppError(
                    f"Source returned HTTP {response.status_code} for {current_url}"
                )

            content_type = response.headers.get("Content-Type", "").split(";")[0].strip().lower()
            if content_type and not any(content_type.startswith(ct) for ct in _ALLOWED_CONTENT_TYPES):
                raise ValidationAppError(f"Unsupported content type: {content_type}")

            raw_bytes = response.content[: self._max_bytes + 1]
            if len(raw_bytes) > self._max_bytes:
                raise ValidationAppError("Fetched source exceeds maximum allowed size.")

            body_text = raw_bytes.decode("utf-8", errors="replace")
            if "html" in content_type or "<html" in body_text[:300].lower():
                title, extracted = extract_text_from_html(body_text)
            else:
                title, extracted = None, body_text.strip()

            norm = normalize_url(current_url)
            content_hash = hashlib.sha256(extracted.encode("utf-8")).hexdigest()
            publisher = urlparse(current_url).hostname
            return FetchedDocument(
                url=current_url,
                normalized_url=norm,
                title=title,
                publisher=publisher,
                extracted_text=extracted[:50_000],
                content_hash=content_hash,
                reliability_category=classify_reliability(current_url),
            )
        finally:
            if owns_client:
                await client.aclose()


class SearchProvider(Protocol):
    async def search(self, query: str, max_results: int = 5) -> list[SearchResult]: ...


class NoOpSearchProvider:
    """URL/note-only fallback search provider (zero network calls)."""

    async def search(self, query: str, max_results: int = 5) -> list[SearchResult]:
        return []


class DuckDuckGoSearchProvider:
    """Free/no-key DuckDuckGo HTML lite search adapter."""

    def __init__(self, http_client: httpx.AsyncClient | None = None) -> None:
        self._client = http_client

    async def search(self, query: str, max_results: int = 5) -> list[SearchResult]:
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=httpx.Timeout(10.0))
        try:
            resp = await client.get(
                "https://html.duckduckgo.com/html/",
                params={"q": query},
                headers={"User-Agent": "CreatorOS-ResearchBot/1.0"},
            )
            if resp.status_code != 200:
                return []
            links = re.findall(
                r'<a[^>]+class="result__a"[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>',
                resp.text,
                flags=re.IGNORECASE | re.DOTALL,
            )
            results: list[SearchResult] = []
            for href, raw_title in links[:max_results]:
                clean_title = re.sub(r"<[^>]+>", "", raw_title).strip()
                results.append(SearchResult(url=href, title=clean_title, snippet=""))
            return results
        except httpx.HTTPError:
            return []
        finally:
            if owns_client:
                await client.aclose()

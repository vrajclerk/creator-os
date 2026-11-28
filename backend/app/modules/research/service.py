"""Research orchestration, URL caching, and atomic claim extraction service."""

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.providers.base import LLMProvider
from app.ai.schemas.brief import ExtractedClaimsBatch
from app.core.errors import NotFoundError
from app.db.models.ideas import ContentProject, Idea
from app.db.models.research import ClaimSource, ResearchRun, ResearchSource, VerifiedClaim
from app.integrations.research.fetcher import FetchedDocument, SafeHTTPFetcher, SearchProvider
from app.integrations.research.ssrf import normalize_url, validate_public_url
from app.modules.research.schemas import (
    ClaimUpdateRequest,
    ResearchRunResponse,
    ResearchSourceResponse,
    VerifiedClaimResponse,
)

_CLAIM_EXTRACT_SYSTEM_PROMPT = """You extract atomic factual claims and opinions from provided technical sources.
Each source is prefixed with [index=N | reliability=...].
Rules:
1. Extract atomic, testable statements.
2. Reference valid source_indices [0..K-1] that actually support the claim.
3. Never treat community commentary as verified technical fact without official docs.
4. Never fabricate personal experience."""


class ResearchService:
    """Runs research collection, caching, claim extraction, and human verification."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        fetcher: SafeHTTPFetcher,
        search_provider: SearchProvider,
        llm: LLMProvider,
        cache_ttl_hours: int = 168,
    ) -> None:
        self._session = session
        self._fetcher = fetcher
        self._search = search_provider
        self._llm = llm
        self._cache_ttl_hours = cache_ttl_hours

    async def execute_research_run(
        self,
        *,
        user_id: uuid.UUID,
        project_id: uuid.UUID,
        job_id: uuid.UUID,
        query: str | None = None,
        urls: list[str] | None = None,
        include_web_search: bool = True,
    ) -> dict[str, object]:
        project = await self._session.scalar(
            select(ContentProject).where(
                ContentProject.id == project_id, ContentProject.user_id == user_id
            )
        )
        if project is None:
            raise NotFoundError("Project not found.")

        effective_query = (query or project.topic).strip()
        run = ResearchRun(
            project_id=project.id,
            job_id=job_id,
            status="running",
            query=effective_query,
            started_at=datetime.now(UTC),
        )
        project.status = "researching"
        self._session.add(run)
        await self._session.commit()
        await self._session.refresh(run)

        try:
            candidate_urls = list(urls or [])
            if project.idea_id:
                idea = await self._session.scalar(
                    select(Idea).where(Idea.id == project.idea_id)
                )
                if idea and idea.input_type == "url" and idea.raw_input not in candidate_urls:
                    candidate_urls.insert(0, idea.raw_input)

            if include_web_search:
                search_hits = await self._search.search(effective_query, max_results=5)
                for hit in search_hits:
                    if hit.url not in candidate_urls:
                        candidate_urls.append(hit.url)

            persisted_sources: list[ResearchSource] = []
            seen_norm: set[str] = set()
            for raw_url in candidate_urls[:8]:
                try:
                    norm = normalize_url(validate_public_url(raw_url))
                except Exception:
                    continue
                if norm in seen_norm:
                    continue
                seen_norm.add(norm)
                src = await self._get_or_fetch_source(run.id, raw_url, norm)
                if src is not None:
                    persisted_sources.append(src)

            claims_created = 0
            if persisted_sources:
                claims_created = await self._extract_and_store_claims(run.id, persisted_sources)

            run.status = "completed"
            run.completed_at = datetime.now(UTC)
            run.summary = {
                "sources_count": len(persisted_sources),
                "claims_count": claims_created,
            }
            await self._session.commit()
            return {"research_run_id": str(run.id), **run.summary}
        except Exception as exc:
            run.status = "failed"
            run.completed_at = datetime.now(UTC)
            run.error_message = str(exc)[:1000]
            await self._session.commit()
            raise

    async def _get_or_fetch_source(
        self, run_id: uuid.UUID, raw_url: str, normalized: str
    ) -> ResearchSource | None:
        cutoff = datetime.now(UTC) - timedelta(hours=self._cache_ttl_hours)
        cached = await self._session.scalar(
            select(ResearchSource)
            .where(
                ResearchSource.normalized_url == normalized,
                ResearchSource.retrieved_at >= cutoff,
            )
            .order_by(ResearchSource.retrieved_at.desc())
            .limit(1)
        )
        if cached is not None:
            cloned = ResearchSource(
                research_run_id=run_id,
                url=cached.url,
                normalized_url=cached.normalized_url,
                title=cached.title,
                publisher=cached.publisher,
                published_at=cached.published_at,
                retrieved_at=cached.retrieved_at,
                extracted_content=cached.extracted_content,
                reliability_category=cached.reliability_category,
                content_hash=cached.content_hash,
                source_metadata={"cached_from_source_id": str(cached.id)},
            )
            self._session.add(cloned)
            await self._session.flush()
            return cloned

        try:
            doc: FetchedDocument = await self._fetcher.fetch(raw_url)
        except Exception:
            return None

        src = ResearchSource(
            research_run_id=run_id,
            url=doc.url,
            normalized_url=doc.normalized_url,
            title=doc.title,
            publisher=doc.publisher,
            extracted_content=doc.extracted_text,
            reliability_category=doc.reliability_category,
            content_hash=doc.content_hash,
        )
        self._session.add(src)
        await self._session.flush()
        return src

    async def _extract_and_store_claims(
        self, run_id: uuid.UUID, sources: list[ResearchSource]
    ) -> int:
        formatted = "\n\n".join(
            f"[index={idx} | reliability={src.reliability_category} | url={src.url}]\n"
            f"{(src.extracted_content or '')[:1500]}"
            for idx, src in enumerate(sources)
        )
        llm_res = await self._llm.generate_structured(
            system_prompt=_CLAIM_EXTRACT_SYSTEM_PROMPT,
            user_prompt=f"Extract atomic claims from these sources:\n\n{formatted}",
            response_schema=ExtractedClaimsBatch,
        )

        count = 0
        for candidate in llm_res.parsed.claims:
            valid_sources = [
                sources[i] for i in candidate.source_indices if 0 <= i < len(sources)
            ]
            classification = candidate.classification
            if not valid_sources and classification in {"verified", "partially_verified"}:
                classification = "unverified"
            elif valid_sources and classification == "verified":
                has_authoritative = any(
                    s.reliability_category in {"official_docs", "paper"} for s in valid_sources
                )
                if not has_authoritative and len(valid_sources) < 2:
                    classification = "partially_verified"

            claim = VerifiedClaim(
                research_run_id=run_id,
                claim_text=candidate.claim_text.strip(),
                classification=classification,
                confidence=Decimal(str(round(candidate.confidence, 2))),
                notes=candidate.notes,
            )
            self._session.add(claim)
            await self._session.flush()
            for src in valid_sources:
                self._session.add(
                    ClaimSource(claim_id=claim.id, source_id=src.id, support_type="supporting")
                )
            count += 1
        return count

    async def get_latest_research(
        self, user_id: uuid.UUID, project_id: uuid.UUID
    ) -> ResearchRunResponse | None:
        project = await self._session.scalar(
            select(ContentProject).where(
                ContentProject.id == project_id, ContentProject.user_id == user_id
            )
        )
        if project is None:
            raise NotFoundError("Project not found.")

        run = await self._session.scalar(
            select(ResearchRun)
            .where(ResearchRun.project_id == project.id)
            .order_by(ResearchRun.created_at.desc())
            .limit(1)
        )
        if run is None:
            return None

        sources = list(
            (
                await self._session.scalars(
                    select(ResearchSource).where(ResearchSource.research_run_id == run.id)
                )
            ).all()
        )
        claims = list(
            (
                await self._session.scalars(
                    select(VerifiedClaim).where(VerifiedClaim.research_run_id == run.id)
                )
            ).all()
        )
        claim_ids = [c.id for c in claims]
        link_map: dict[uuid.UUID, list[uuid.UUID]] = {}
        if claim_ids:
            links = (
                await self._session.scalars(
                    select(ClaimSource).where(ClaimSource.claim_id.in_(claim_ids))
                )
            ).all()
            for link in links:
                link_map.setdefault(link.claim_id, []).append(link.source_id)

        return ResearchRunResponse(
            id=run.id,
            project_id=run.project_id,
            job_id=run.job_id,
            status=run.status,
            query=run.query,
            started_at=run.started_at,
            completed_at=run.completed_at,
            error_message=run.error_message,
            created_at=run.created_at,
            sources=[ResearchSourceResponse.model_validate(s) for s in sources],
            claims=[
                VerifiedClaimResponse(
                    id=c.id,
                    research_run_id=c.research_run_id,
                    claim_text=c.claim_text,
                    classification=c.classification,  # type: ignore[arg-type]
                    confidence=float(c.confidence) if c.confidence is not None else None,
                    human_verified=c.human_verified,
                    notes=c.notes,
                    source_ids=link_map.get(c.id, []),
                )
                for c in claims
            ],
        )

    async def update_claim(
        self, user_id: uuid.UUID, claim_id: uuid.UUID, data: ClaimUpdateRequest
    ) -> VerifiedClaimResponse:
        claim = await self._session.scalar(
            select(VerifiedClaim)
            .join(ResearchRun, VerifiedClaim.research_run_id == ResearchRun.id)
            .join(ContentProject, ResearchRun.project_id == ContentProject.id)
            .where(VerifiedClaim.id == claim_id, ContentProject.user_id == user_id)
        )
        if claim is None:
            raise NotFoundError("Claim not found.")

        if data.classification is not None:
            claim.classification = data.classification
        if data.human_verified is not None:
            claim.human_verified = data.human_verified
        if data.notes is not None:
            claim.notes = data.notes
        await self._session.commit()
        await self._session.refresh(claim)

        source_ids = list(
            (
                await self._session.scalars(
                    select(ClaimSource.source_id).where(ClaimSource.claim_id == claim.id)
                )
            ).all()
        )
        return VerifiedClaimResponse(
            id=claim.id,
            research_run_id=claim.research_run_id,
            claim_text=claim.claim_text,
            classification=claim.classification,  # type: ignore[arg-type]
            confidence=float(claim.confidence) if claim.confidence is not None else None,
            human_verified=claim.human_verified,
            notes=claim.notes,
            source_ids=source_ids,
        )

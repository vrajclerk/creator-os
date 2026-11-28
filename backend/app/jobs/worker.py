"""Job execution handlers and PostgreSQL SKIP LOCKED durable worker."""

import asyncio
import socket
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.providers.factory import get_llm_provider
from app.core.config import Settings, get_settings
from app.core.errors import AppError, RateLimitError
from app.core.logging import configure_logging, get_logger, job_id_ctx
from app.db.models.jobs import Job
from app.db.session import AsyncSessionLocal
from app.integrations.research.fetcher import (
    DuckDuckGoSearchProvider,
    NoOpSearchProvider,
    SafeHTTPFetcher,
    SearchProvider,
)
from app.modules.projects.service import BriefService
from app.modules.research.service import ResearchService

logger = get_logger(__name__)


def _build_search_provider(settings: Settings) -> SearchProvider:
    if settings.research_search_provider == "duckduckgo":
        return DuckDuckGoSearchProvider()
    return NoOpSearchProvider()


async def execute_job(session: AsyncSession, job: Job, settings: Settings) -> dict[str, object]:
    """Dispatch a claimed job to the appropriate Phase 1 domain handler."""
    llm = get_llm_provider(settings)
    if job.job_type == "research_project":
        assert job.project_id is not None
        research_service = ResearchService(
            session,
            fetcher=SafeHTTPFetcher(max_bytes=settings.research_max_response_bytes),
            search_provider=_build_search_provider(settings),
            llm=llm,
            cache_ttl_hours=settings.research_cache_ttl_hours,
        )
        raw_urls = job.payload.get("urls")
        urls = [str(u) for u in raw_urls] if isinstance(raw_urls, list) else []
        raw_query = job.payload.get("query")
        return await research_service.execute_research_run(
            user_id=job.user_id,
            project_id=job.project_id,
            job_id=job.id,
            query=str(raw_query) if raw_query else None,
            urls=urls,
            include_web_search=bool(job.payload.get("include_web_search", True)),
        )

    if job.job_type == "generate_master_brief":
        assert job.project_id is not None
        brief_service = BriefService(session, llm)
        return await brief_service.generate_master_brief(
            user_id=job.user_id,
            project_id=job.project_id,
            model=settings.gemini_editorial_model,
        )

    raise AppError(
        f"Unsupported job type in Phase 1 worker: {job.job_type}",
        code="unsupported_job_type",
        status_code=400,
        retryable=False,
    )


async def claim_next_job(session: AsyncSession, worker_id: str) -> Job | None:
    """Atomically claim one queued job using PostgreSQL FOR UPDATE SKIP LOCKED."""
    now = datetime.now(UTC)
    stmt = (
        select(Job)
        .where(Job.status == "queued", Job.run_after <= now)
        .order_by(Job.priority.desc(), Job.created_at.asc())
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    job = await session.scalar(stmt)
    if job is None:
        return None
    job.status = "running"
    job.locked_at = now
    job.locked_by = worker_id
    job.attempts += 1
    await session.commit()
    await session.refresh(job)
    return job


async def reap_stale_leases(session: AsyncSession, lease_timeout_seconds: int = 600) -> int:
    """Re-queue or fail jobs whose worker lease expired."""
    cutoff = datetime.now(UTC) - timedelta(seconds=lease_timeout_seconds)
    stale_jobs = list(
        (
            await session.scalars(
                select(Job).where(Job.status == "running", Job.locked_at < cutoff)
            )
        ).all()
    )
    reclaimed = 0
    for job in stale_jobs:
        if job.attempts < job.max_attempts:
            job.status = "queued"
            job.run_after = datetime.now(UTC)
            job.last_error = "Worker lease expired; re-queued by reaper."
            job.error_class = "lease_expired"
        else:
            job.status = "dead_letter"
            job.last_error = "Worker lease expired after max attempts."
            job.error_class = "lease_expired"
        job.locked_at = None
        job.locked_by = None
        reclaimed += 1
    if reclaimed:
        await session.commit()
    return reclaimed


async def process_one_job(
    session_factory: async_sessionmaker[AsyncSession],
    worker_id: str,
    settings: Settings,
) -> bool:
    """Claim and run a single job; returns True if a job was processed."""
    async with session_factory() as session:
        job = await claim_next_job(session, worker_id)
        if job is None:
            return False

        token = job_id_ctx.set(str(job.id))
        try:
            result = await execute_job(session, job, settings)
            await session.execute(
                update(Job)
                .where(Job.id == job.id)
                .values(
                    status="succeeded",
                    result=result,
                    locked_at=None,
                    locked_by=None,
                    last_error=None,
                    error_class=None,
                    updated_at=datetime.now(UTC),
                )
            )
            await session.commit()
            logger.info("Job succeeded", extra={"extra_fields": {"job_type": job.job_type}})
        except Exception as exc:
            await session.rollback()
            retryable = isinstance(exc, AppError) and exc.retryable
            delay_seconds = (
                exc.retry_after_seconds
                if isinstance(exc, RateLimitError)
                else min(300, (2**job.attempts) * 15)
            )
            next_status = (
                "queued"
                if (retryable and job.attempts < job.max_attempts)
                else ("dead_letter" if job.attempts >= job.max_attempts else "failed")
            )
            await session.execute(
                update(Job)
                .where(Job.id == job.id)
                .values(
                    status=next_status,
                    run_after=datetime.now(UTC) + timedelta(seconds=delay_seconds),
                    locked_at=None,
                    locked_by=None,
                    last_error=str(exc)[:1000],
                    error_class=type(exc).__name__,
                    updated_at=datetime.now(UTC),
                )
            )
            await session.commit()
            logger.warning(
                "Job failed",
                extra={"extra_fields": {"job_type": job.job_type, "next_status": next_status}},
            )
        finally:
            job_id_ctx.reset(token)
        return True


async def run_worker_forever(settings: Settings | None = None) -> None:
    """Poll loop for the standalone CreatorOS worker process."""
    cfg = settings or get_settings()
    configure_logging(cfg.app_env)
    worker_id = f"{socket.gethostname()}-{uuid.uuid4().hex[:8]}"
    logger.info("Starting CreatorOS worker", extra={"extra_fields": {"worker_id": worker_id}})
    last_reap = datetime.now(UTC)

    while True:
        processed = await process_one_job(AsyncSessionLocal, worker_id, cfg)
        now = datetime.now(UTC)
        if (now - last_reap).total_seconds() >= 60:
            async with AsyncSessionLocal() as session:
                await reap_stale_leases(session, cfg.worker_lease_timeout_seconds)
            last_reap = now
        if not processed:
            await asyncio.sleep(cfg.worker_poll_interval_seconds)


if __name__ == "__main__":
    asyncio.run(run_worker_forever())

"""Durable PostgreSQL job dispatcher."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.core.logging import correlation_id_ctx
from app.db.models.jobs import Job


class JobDispatcher:
    """Enqueue and inspect durable background jobs."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def enqueue(
        self,
        *,
        user_id: uuid.UUID,
        job_type: str,
        payload: dict[str, object],
        project_id: uuid.UUID | None = None,
        variant_id: uuid.UUID | None = None,
        idempotency_key: str | None = None,
        priority: int = 0,
        max_attempts: int = 3,
    ) -> Job:
        if idempotency_key:
            existing = await self._session.scalar(
                select(Job).where(Job.idempotency_key == idempotency_key)
            )
            if existing is not None:
                return existing

        cid_raw = correlation_id_ctx.get()
        try:
            correlation_id = uuid.UUID(cid_raw) if cid_raw else uuid.uuid4()
        except ValueError:
            correlation_id = uuid.uuid4()

        job = Job(
            user_id=user_id,
            job_type=job_type,
            project_id=project_id,
            variant_id=variant_id,
            payload=payload,
            status="queued",
            priority=priority,
            max_attempts=max_attempts,
            run_after=datetime.now(UTC),
            idempotency_key=idempotency_key,
            correlation_id=correlation_id,
        )
        self._session.add(job)
        await self._session.commit()
        await self._session.refresh(job)
        return job

    async def get_job(self, user_id: uuid.UUID, job_id: uuid.UUID) -> Job:
        job = await self._session.scalar(
            select(Job).where(Job.id == job_id, Job.user_id == user_id)
        )
        if job is None:
            raise NotFoundError("Job not found.")
        return job

    async def list_jobs(
        self, user_id: uuid.UUID, *, project_id: uuid.UUID | None = None, limit: int = 50
    ) -> list[Job]:
        stmt = select(Job).where(Job.user_id == user_id)
        if project_id is not None:
            stmt = stmt.where(Job.project_id == project_id)
        return list(
            (await self._session.scalars(stmt.order_by(Job.created_at.desc()).limit(limit))).all()
        )

"""Background jobs status and inspection endpoints."""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.db.models.identity import User
from app.db.session import get_db_session
from app.jobs.dispatcher import JobDispatcher

router = APIRouter(prefix="/jobs", tags=["jobs"])


class JobResponse(BaseModel):
    id: uuid.UUID
    job_type: str
    project_id: uuid.UUID | None
    variant_id: uuid.UUID | None
    status: str
    attempts: int
    max_attempts: int
    result: dict[str, object] | None
    last_error: str | None
    error_class: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


@router.get("", response_model=list[JobResponse])
async def list_jobs(
    project_id: uuid.UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> list[JobResponse]:
    jobs = await JobDispatcher(session).list_jobs(current_user.id, project_id=project_id, limit=limit)
    return [JobResponse.model_validate(j) for j in jobs]


@router.get("/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> JobResponse:
    job = await JobDispatcher(session).get_job(current_user.id, job_id)
    return JobResponse.model_validate(job)

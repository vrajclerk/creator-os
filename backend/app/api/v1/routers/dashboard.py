"""Dashboard summary endpoint."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.db.models.identity import User
from app.db.models.ideas import ContentProject, Idea
from app.db.models.jobs import Job
from app.db.session import get_db_session

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


class DashboardSummaryResponse(BaseModel):
    ideas_in_inbox: int
    projects_research_pending: int
    projects_brief_ready: int
    recent_failed_jobs: int


@router.get("", response_model=DashboardSummaryResponse)
async def get_dashboard(
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> DashboardSummaryResponse:
    """Return Phase 1 workspace counters for the authenticated owner."""
    ideas_in_inbox = int(
        await session.scalar(
            select(func.count())
            .select_from(Idea)
            .where(Idea.user_id == current_user.id, Idea.status == "inbox")
        )
        or 0
    )
    projects_research_pending = int(
        await session.scalar(
            select(func.count())
            .select_from(ContentProject)
            .where(
                ContentProject.user_id == current_user.id,
                ContentProject.status.in_(["research_pending", "researching"]),
            )
        )
        or 0
    )
    projects_brief_ready = int(
        await session.scalar(
            select(func.count())
            .select_from(ContentProject)
            .where(
                ContentProject.user_id == current_user.id,
                ContentProject.status == "brief_ready",
            )
        )
        or 0
    )
    recent_failed_jobs = int(
        await session.scalar(
            select(func.count())
            .select_from(Job)
            .where(
                Job.user_id == current_user.id,
                Job.status.in_(["failed", "dead_letter"]),
            )
        )
        or 0
    )
    return DashboardSummaryResponse(
        ideas_in_inbox=ideas_in_inbox,
        projects_research_pending=projects_research_pending,
        projects_brief_ready=projects_brief_ready,
        recent_failed_jobs=recent_failed_jobs,
    )

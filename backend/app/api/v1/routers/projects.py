"""Projects, Master Brief, and Research endpoints."""

import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.db.models.identity import User
from app.db.session import get_db_session
from app.jobs.dispatcher import JobDispatcher
from app.modules.projects.schemas import BriefUpdateRequest, ProjectCreate, ProjectResponse, ProjectUpdate
from app.modules.projects.service import ProjectService
from app.modules.research.schemas import ClaimUpdateRequest, ResearchRunResponse, StartResearchRequest, VerifiedClaimResponse
from app.modules.research.service import ResearchService
from app.integrations.research.fetcher import NoOpSearchProvider, SafeHTTPFetcher
from app.ai.providers.openai_compat import MockLLMProvider

router = APIRouter(tags=["projects-and-research"])


class ProjectListResponse(BaseModel):
    items: list[ProjectResponse]
    total: int
    limit: int
    offset: int


class JobEnqueuedResponse(BaseModel):
    job_id: uuid.UUID
    job_type: str
    status: str


@router.post("/projects", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> ProjectResponse:
    project = await ProjectService(session).create_project(current_user.id, payload)
    return ProjectResponse.model_validate(project)


@router.get("/projects", response_model=ProjectListResponse)
async def list_projects(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> ProjectListResponse:
    items, total = await ProjectService(session).list_projects(
        current_user.id, status=status_filter, limit=limit, offset=offset
    )
    return ProjectListResponse(
        items=[ProjectResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/projects/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> ProjectResponse:
    project = await ProjectService(session).get_project(current_user.id, project_id)
    return ProjectResponse.model_validate(project)


@router.patch("/projects/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: uuid.UUID,
    payload: ProjectUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> ProjectResponse:
    project = await ProjectService(session).update_project(current_user.id, project_id, payload)
    return ProjectResponse.model_validate(project)


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    await ProjectService(session).delete_project(current_user.id, project_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/projects/{project_id}/research",
    response_model=JobEnqueuedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def trigger_research(
    project_id: uuid.UUID,
    payload: StartResearchRequest | None = None,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> JobEnqueuedResponse:
    await ProjectService(session).get_project(current_user.id, project_id)
    req = payload or StartResearchRequest()
    job = await JobDispatcher(session).enqueue(
        user_id=current_user.id,
        job_type="research_project",
        project_id=project_id,
        payload=req.model_dump(mode="json"),
    )
    return JobEnqueuedResponse(job_id=job.id, job_type=job.job_type, status=job.status)


@router.get("/projects/{project_id}/research", response_model=ResearchRunResponse | None)
async def get_research(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> ResearchRunResponse | None:
    svc = ResearchService(
        session,
        fetcher=SafeHTTPFetcher(),
        search_provider=NoOpSearchProvider(),
        llm=MockLLMProvider(),
    )
    return await svc.get_latest_research(current_user.id, project_id)


@router.patch("/claims/{claim_id}", response_model=VerifiedClaimResponse)
async def update_claim(
    claim_id: uuid.UUID,
    payload: ClaimUpdateRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> VerifiedClaimResponse:
    svc = ResearchService(
        session,
        fetcher=SafeHTTPFetcher(),
        search_provider=NoOpSearchProvider(),
        llm=MockLLMProvider(),
    )
    return await svc.update_claim(current_user.id, claim_id, payload)


@router.post(
    "/projects/{project_id}/brief/generate",
    response_model=JobEnqueuedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def trigger_master_brief_generation(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> JobEnqueuedResponse:
    await ProjectService(session).get_project(current_user.id, project_id)
    job = await JobDispatcher(session).enqueue(
        user_id=current_user.id,
        job_type="generate_master_brief",
        project_id=project_id,
        payload={},
    )
    return JobEnqueuedResponse(job_id=job.id, job_type=job.job_type, status=job.status)


@router.patch("/projects/{project_id}/brief", response_model=ProjectResponse)
async def update_master_brief(
    project_id: uuid.UUID,
    payload: BriefUpdateRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> ProjectResponse:
    project = await ProjectService(session).update_brief(current_user.id, project_id, payload)
    return ProjectResponse.model_validate(project)

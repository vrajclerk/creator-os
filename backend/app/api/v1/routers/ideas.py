"""Ideas API router."""

import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.db.models.identity import User
from app.db.session import get_db_session
from app.modules.ideas.schemas import IdeaConvertRequest, IdeaCreate, IdeaResponse, IdeaUpdate
from app.modules.ideas.service import IdeaService
from app.modules.projects.schemas import ProjectResponse

router = APIRouter(prefix="/ideas", tags=["ideas"])


class IdeaListResponse(BaseModel):
    items: list[IdeaResponse]
    total: int
    limit: int
    offset: int


@router.post("", response_model=IdeaResponse, status_code=status.HTTP_201_CREATED)
async def create_idea(
    payload: IdeaCreate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> IdeaResponse:
    return await IdeaService(session).create_idea(current_user.id, payload)


@router.get("", response_model=IdeaListResponse)
async def list_ideas(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> IdeaListResponse:
    items, total = await IdeaService(session).list_ideas(
        current_user.id, status=status_filter, limit=limit, offset=offset
    )
    return IdeaListResponse(
        items=[IdeaResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{idea_id}", response_model=IdeaResponse)
async def get_idea(
    idea_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> IdeaResponse:
    idea = await IdeaService(session).get_idea(current_user.id, idea_id)
    return IdeaResponse.model_validate(idea)


@router.patch("/{idea_id}", response_model=IdeaResponse)
async def update_idea(
    idea_id: uuid.UUID,
    payload: IdeaUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> IdeaResponse:
    idea = await IdeaService(session).update_idea(current_user.id, idea_id, payload)
    return IdeaResponse.model_validate(idea)


@router.delete("/{idea_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_idea(
    idea_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    await IdeaService(session).delete_idea(current_user.id, idea_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{idea_id}/convert", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def convert_idea_to_project(
    idea_id: uuid.UUID,
    payload: IdeaConvertRequest,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> ProjectResponse:
    project = await IdeaService(session).convert_to_project(current_user.id, idea_id, payload)
    return ProjectResponse.model_validate(project)

"""Ideas business logic: intake, duplicate detection, and conversion to ContentProject."""

import hashlib
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFoundError
from app.db.models.ideas import ContentProject, Idea
from app.integrations.research.ssrf import normalize_url, validate_public_url
from app.modules.ideas.schemas import IdeaConvertRequest, IdeaCreate, IdeaResponse, IdeaUpdate


def _compute_input_hash(input_type: str, raw_input: str, normalized_url: str | None) -> str:
    canonical = normalized_url if normalized_url else " ".join(raw_input.strip().lower().split())
    return hashlib.sha256(f"{input_type}:{canonical}".encode("utf-8")).hexdigest()


class IdeaService:
    """Service managing user ideas."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_idea(self, user_id: uuid.UUID, data: IdeaCreate) -> IdeaResponse:
        normalized_url: str | None = None
        if data.input_type == "url":
            validated = validate_public_url(data.raw_input)
            normalized_url = normalize_url(validated)

        input_hash = _compute_input_hash(data.input_type, data.raw_input, normalized_url)

        existing = await self._session.scalar(
            select(Idea.id)
            .where(Idea.user_id == user_id, Idea.input_hash == input_hash)
            .order_by(Idea.created_at.desc())
            .limit(1)
        )

        idea = Idea(
            user_id=user_id,
            input_type=data.input_type,
            raw_input=data.raw_input.strip(),
            normalized_url=normalized_url,
            input_hash=input_hash,
            title=data.title.strip() if data.title else None,
            tags=[t.strip() for t in data.tags if t.strip()],
            status="inbox",
        )
        self._session.add(idea)
        await self._session.commit()
        await self._session.refresh(idea)

        response = IdeaResponse.model_validate(idea)
        if existing is not None:
            response.duplicate_warning = True
            response.existing_duplicate_id = existing
        return response

    async def list_ideas(
        self, user_id: uuid.UUID, *, status: str | None = None, limit: int = 50, offset: int = 0
    ) -> tuple[list[Idea], int]:
        filters = [Idea.user_id == user_id]
        if status:
            filters.append(Idea.status == status)

        total = int(
            await self._session.scalar(select(func.count()).select_from(Idea).where(*filters)) or 0
        )
        rows = list(
            (
                await self._session.scalars(
                    select(Idea)
                    .where(*filters)
                    .order_by(Idea.created_at.desc())
                    .limit(limit)
                    .offset(offset)
                )
            ).all()
        )
        return rows, total

    async def get_idea(self, user_id: uuid.UUID, idea_id: uuid.UUID) -> Idea:
        idea = await self._session.scalar(
            select(Idea).where(Idea.id == idea_id, Idea.user_id == user_id)
        )
        if idea is None:
            raise NotFoundError("Idea not found.")
        return idea

    async def update_idea(self, user_id: uuid.UUID, idea_id: uuid.UUID, data: IdeaUpdate) -> Idea:
        idea = await self.get_idea(user_id, idea_id)
        if data.title is not None:
            idea.title = data.title.strip()
        if data.raw_input is not None:
            idea.raw_input = data.raw_input.strip()
            if idea.input_type == "url":
                idea.normalized_url = normalize_url(validate_public_url(idea.raw_input))
            idea.input_hash = _compute_input_hash(
                idea.input_type, idea.raw_input, idea.normalized_url
            )
        if data.tags is not None:
            idea.tags = [t.strip() for t in data.tags if t.strip()]
        if data.status is not None:
            idea.status = data.status
        await self._session.commit()
        await self._session.refresh(idea)
        return idea

    async def delete_idea(self, user_id: uuid.UUID, idea_id: uuid.UUID) -> None:
        idea = await self.get_idea(user_id, idea_id)
        await self._session.delete(idea)
        await self._session.commit()

    async def convert_to_project(
        self, user_id: uuid.UUID, idea_id: uuid.UUID, data: IdeaConvertRequest
    ) -> ContentProject:
        idea = await self.get_idea(user_id, idea_id)
        title = (data.title or idea.title or idea.raw_input[:80]).strip()
        topic = (data.topic or idea.raw_input[:250]).strip()

        project = ContentProject(
            user_id=user_id,
            idea_id=idea.id,
            title=title,
            topic=topic,
            personal_experience=data.personal_experience.strip()
            if data.personal_experience
            else None,
            status="research_pending",
        )
        idea.status = "converted"
        self._session.add(project)
        await self._session.commit()
        await self._session.refresh(project)
        return project

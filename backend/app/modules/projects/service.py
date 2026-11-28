"""ContentProject CRUD and Master Brief synthesis service."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.providers.base import LLMProvider
from app.ai.schemas.brief import MasterBriefSchema, PersonalExperienceSection, VerifiedFactItem
from app.core.errors import NotFoundError
from app.db.models.ideas import ContentProject
from app.db.models.research import ClaimSource, ResearchRun, ResearchSource, VerifiedClaim
from app.modules.projects.schemas import BriefUpdateRequest, ProjectCreate, ProjectUpdate

_MASTER_BRIEF_SYSTEM_PROMPT = """You are an editorial research synthesizer for a software developer.
Synthesize the provided topic, research sources, verified claims, and optional personal experience into a MasterBrief JSON object.
Rules:
1. Distinguish verified_facts from opinions.
2. NEVER invent personal_experience. If the user did not supply personal experience, set provided_by_user=false and details=null.
3. Only reference source_ids that exist in the provided source list.
4. Keep positioning authentic to a working full-stack developer (avoid guru/universal authority claims)."""


class ProjectService:
    """Service for ContentProjects and Master Briefs."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_project(self, user_id: uuid.UUID, data: ProjectCreate) -> ContentProject:
        project = ContentProject(
            user_id=user_id,
            idea_id=data.idea_id,
            title=data.title.strip(),
            topic=data.topic.strip(),
            personal_experience=data.personal_experience.strip()
            if data.personal_experience
            else None,
            status="research_pending",
        )
        self._session.add(project)
        await self._session.commit()
        await self._session.refresh(project)
        return project

    async def list_projects(
        self, user_id: uuid.UUID, *, status: str | None = None, limit: int = 50, offset: int = 0
    ) -> tuple[list[ContentProject], int]:
        filters = [ContentProject.user_id == user_id]
        if status:
            filters.append(ContentProject.status == status)
        total = int(
            await self._session.scalar(
                select(func.count()).select_from(ContentProject).where(*filters)
            )
            or 0
        )
        rows = list(
            (
                await self._session.scalars(
                    select(ContentProject)
                    .where(*filters)
                    .order_by(ContentProject.created_at.desc())
                    .limit(limit)
                    .offset(offset)
                )
            ).all()
        )
        return rows, total

    async def get_project(self, user_id: uuid.UUID, project_id: uuid.UUID) -> ContentProject:
        project = await self._session.scalar(
            select(ContentProject).where(
                ContentProject.id == project_id, ContentProject.user_id == user_id
            )
        )
        if project is None:
            raise NotFoundError("Project not found.")
        return project

    async def update_project(
        self, user_id: uuid.UUID, project_id: uuid.UUID, data: ProjectUpdate
    ) -> ContentProject:
        project = await self.get_project(user_id, project_id)
        if data.title is not None:
            project.title = data.title.strip()
        if data.topic is not None:
            project.topic = data.topic.strip()
        if data.personal_experience is not None:
            project.personal_experience = data.personal_experience.strip() or None
        if data.status is not None:
            project.status = data.status
        await self._session.commit()
        await self._session.refresh(project)
        return project

    async def delete_project(self, user_id: uuid.UUID, project_id: uuid.UUID) -> None:
        project = await self.get_project(user_id, project_id)
        await self._session.delete(project)
        await self._session.commit()

    async def update_brief(
        self, user_id: uuid.UUID, project_id: uuid.UUID, data: BriefUpdateRequest
    ) -> ContentProject:
        project = await self.get_project(user_id, project_id)
        brief = data.master_brief
        # Enforce non-fabrication rule even on manual updates if no user text exists
        if not brief.personal_experience.details:
            brief.personal_experience.provided_by_user = False
        project.master_brief = brief.model_dump(mode="json")
        project.master_brief_version += 1
        if project.status in {"research_pending", "researching"}:
            project.status = "brief_ready"
        await self._session.commit()
        await self._session.refresh(project)
        return project


class BriefService:
    """Generates a validated MasterBrief from project research."""

    def __init__(self, session: AsyncSession, llm: LLMProvider) -> None:
        self._session = session
        self._llm = llm

    async def generate_master_brief(
        self, *, user_id: uuid.UUID, project_id: uuid.UUID, model: str | None = None
    ) -> dict[str, object]:
        project = await ProjectService(self._session).get_project(user_id, project_id)

        latest_run = await self._session.scalar(
            select(ResearchRun)
            .where(ResearchRun.project_id == project.id)
            .order_by(ResearchRun.created_at.desc())
            .limit(1)
        )
        sources: list[ResearchSource] = []
        claims: list[VerifiedClaim] = []
        claim_source_map: dict[uuid.UUID, list[uuid.UUID]] = {}

        if latest_run is not None:
            sources = list(
                (
                    await self._session.scalars(
                        select(ResearchSource).where(ResearchSource.research_run_id == latest_run.id)
                    )
                ).all()
            )
            claims = list(
                (
                    await self._session.scalars(
                        select(VerifiedClaim).where(VerifiedClaim.research_run_id == latest_run.id)
                    )
                ).all()
            )
            if claims:
                links = (
                    await self._session.scalars(
                        select(ClaimSource).where(
                            ClaimSource.claim_id.in_([c.id for c in claims])
                        )
                    )
                ).all()
                for link in links:
                    claim_source_map.setdefault(link.claim_id, []).append(link.source_id)

        valid_source_ids = {s.id for s in sources}
        sources_text = "\n".join(
            f"- [{s.id}] ({s.reliability_category}) {s.title or s.url}: {(s.extracted_content or '')[:600]}"
            for s in sources
        )
        claims_text = "\n".join(
            f"- [{c.classification}] (sources={claim_source_map.get(c.id, [])}) {c.claim_text}"
            for c in claims
        )
        user_exp = project.personal_experience.strip() if project.personal_experience else ""

        prompt = (
            f"Title: {project.title}\n"
            f"Topic: {project.topic}\n"
            f"User Personal Experience Provided: {user_exp or 'NONE'}\n\n"
            f"Sources:\n{sources_text or 'None'}\n\n"
            f"Extracted Claims:\n{claims_text or 'None'}\n\n"
            "Return JSON matching MasterBriefSchema."
        )
        llm_res = await self._llm.generate_structured(
            system_prompt=_MASTER_BRIEF_SYSTEM_PROMPT,
            user_prompt=prompt,
            response_schema=MasterBriefSchema,
            model=model,
        )
        brief = llm_res.parsed

        # Hard domain guardrail: never allow model to fabricate personal experience
        if not user_exp:
            brief.personal_experience = PersonalExperienceSection(
                provided_by_user=False, details=None
            )
        else:
            brief.personal_experience = PersonalExperienceSection(
                provided_by_user=True, details=user_exp
            )

        # Strip hallucinated source_ids not belonging to this research run
        cleaned_facts: list[VerifiedFactItem] = []
        for fact in brief.verified_facts:
            kept_ids = [sid for sid in fact.source_ids if sid in valid_source_ids]
            cleaned_facts.append(
                VerifiedFactItem(claim=fact.claim, source_ids=kept_ids, confidence=fact.confidence)
            )
        brief.verified_facts = cleaned_facts
        brief.source_ids = [sid for sid in brief.source_ids if sid in valid_source_ids]
        if not brief.source_ids and sources:
            brief.source_ids = [s.id for s in sources]

        project.master_brief = brief.model_dump(mode="json")
        project.master_brief_version += 1
        project.status = "brief_ready"
        await self._session.commit()

        return {
            "project_id": str(project.id),
            "master_brief_version": project.master_brief_version,
            "provider": llm_res.provider,
            "model": llm_res.model,
            "usage": {
                "input_tokens": llm_res.usage.input_tokens,
                "output_tokens": llm_res.usage.output_tokens,
            },
        }

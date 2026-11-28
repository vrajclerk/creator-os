"""Unit tests for LLM providers, MasterBrief schema guardrails, and BriefService."""

import asyncio
import json
import uuid
from dataclasses import dataclass, field
from typing import Any

import httpx
import pytest

from app.ai.providers.gemini import GeminiProvider
from app.ai.providers.openai_compat import MockLLMProvider
from app.ai.schemas.brief import MasterBriefSchema
from app.core.errors import RateLimitError
from app.db.models.ideas import ContentProject
from app.modules.projects.service import BriefService


@dataclass
class _FakeResult:
    items: list[Any] = field(default_factory=list)

    def all(self) -> list[Any]:
        return self.items


class _FakeBriefSession:
    def __init__(self, project: ContentProject) -> None:
        self.project = project
        self.committed = False

    async def scalar(self, stmt: Any) -> Any:
        sql = str(stmt)
        if "FROM content_projects" in sql:
            return self.project
        return None

    async def scalars(self, stmt: Any) -> _FakeResult:
        return _FakeResult([])

    async def commit(self) -> None:
        self.committed = True


def test_gemini_provider_parses_structured_json_and_handles_rate_limit() -> None:
    async def run() -> None:
        def ok_handler(request: httpx.Request) -> httpx.Response:
            assert request.headers["x-goog-api-key"] == "fake-key"
            body = {
                "topic": "PostgreSQL Queues",
                "angle": "Why SKIP LOCKED beats premature Redis",
                "audience": ["backend developers"],
                "content_objective": "educate",
                "technical_depth": "intermediate",
                "key_insights": ["Row-level locks avoid extra infra"],
                "verified_facts": [],
                "opinions": ["Start simple"],
                "personal_experience": {"provided_by_user": False, "details": None},
                "limitations": [],
                "keywords": ["postgresql", "fastapi"],
                "internal_link_candidates": [],
                "source_ids": [],
            }
            return httpx.Response(
                200,
                json={
                    "candidates": [
                        {
                            "content": {"parts": [{"text": json.dumps(body)}]},
                            "finishReason": "STOP",
                        }
                    ],
                    "usageMetadata": {
                        "promptTokenCount": 100,
                        "candidatesTokenCount": 50,
                        "totalTokenCount": 150,
                    },
                },
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(ok_handler)) as client:
            provider = GeminiProvider(api_key="fake-key", http_client=client)
            res = await provider.generate_structured(
                system_prompt="sys",
                user_prompt="user",
                response_schema=MasterBriefSchema,
            )
            assert res.parsed.topic == "PostgreSQL Queues"
            assert res.usage.total_tokens == 150

        def rate_limit_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(429, headers={"Retry-After": "42"})

        async with httpx.AsyncClient(transport=httpx.MockTransport(rate_limit_handler)) as client:
            provider = GeminiProvider(api_key="fake-key", http_client=client)
            with pytest.raises(RateLimitError) as exc_info:
                await provider.generate_text(system_prompt="s", user_prompt="u")
            assert exc_info.value.retry_after_seconds == 42

    asyncio.run(run())


def test_brief_service_enforces_no_fabricated_personal_experience() -> None:
    async def run() -> None:
        user_id = uuid.uuid4()
        project = ContentProject(
            id=uuid.uuid4(),
            user_id=user_id,
            title="SKIP LOCKED Guide",
            topic="Durable jobs in PostgreSQL",
            personal_experience=None,
            master_brief_version=0,
            status="research_pending",
        )

        # Even if an LLM attempts to hallucinate personal experience, BriefService must strip it.
        def hallucinating_mock(schema: type[Any], prompt: str) -> MasterBriefSchema:
            return MasterBriefSchema(
                topic="Durable jobs",
                angle="Practical architecture",
                personal_experience={
                    "provided_by_user": True,
                    "details": "In my 10 years at FAANG I scaled 1B jobs...",
                },
            )

        session = _FakeBriefSession(project)
        svc = BriefService(session, MockLLMProvider(structured_handler=hallucinating_mock))  # type: ignore[arg-type]
        result = await svc.generate_master_brief(user_id=user_id, project_id=project.id)

        assert session.committed is True
        assert result["master_brief_version"] == 1
        assert project.status == "brief_ready"
        assert project.master_brief is not None
        assert project.master_brief["personal_experience"]["provided_by_user"] is False
        assert project.master_brief["personal_experience"]["details"] is None

    asyncio.run(run())

"""FastAPI Phase 1 API endpoint contract tests."""

import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import jwt

from app.api.v1.deps import get_current_user
from app.core.config import Settings
from app.db.models.identity import User
from app.db.session import get_db_session
from app.main import create_app


class _DummySession:
    async def execute(self, stmt: Any) -> int:
        return 1

    async def scalar(self, stmt: Any) -> Any:
        return 0


def _make_settings() -> Settings:
    return Settings(
        app_env="test",
        llm_primary_provider="mock",
        supabase_jwt_secret="test-supabase-jwt-secret-key-at-least-32-bytes",
        supabase_jwt_audience="authenticated",
    )


def test_healthz_readyz_and_auth_guard() -> None:
    async def run() -> None:
        settings = _make_settings()
        app = create_app(settings)

        async def override_db() -> Any:
            yield _DummySession()

        app.dependency_overrides[get_db_session] = override_db

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            health = await client.get("/healthz")
            assert health.status_code == 200
            assert health.json() == {"status": "ok"}
            assert "X-Correlation-ID" in health.headers

            ready = await client.get("/readyz")
            assert ready.status_code == 200
            assert ready.json() == {"status": "ready"}

            unauth = await client.get("/api/v1/ideas")
            assert unauth.status_code == 401
            body = unauth.json()
            assert body["error"]["code"] == "unauthorized"

    asyncio.run(run())


def test_auth_me_and_dashboard_with_supabase_jwt_override() -> None:
    async def run() -> None:
        settings = _make_settings()
        app = create_app(settings)
        owner = User(
            id=uuid.uuid4(),
            email="owner@creatoros.dev",
            display_name="Owner Dev",
            role="owner",
            is_active=True,
        )

        async def override_db() -> Any:
            yield _DummySession()

        async def override_user() -> User:
            return owner

        app.dependency_overrides[get_db_session] = override_db
        app.dependency_overrides[get_current_user] = override_user

        token = jwt.encode(
            {
                "sub": str(owner.id),
                "email": owner.email,
                "aud": "authenticated",
                "exp": datetime.now(UTC) + timedelta(minutes=10),
            },
            settings.supabase_jwt_secret,
            algorithm="HS256",
        )

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            me = await client.get(
                "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
            )
            assert me.status_code == 200
            assert me.json()["email"] == "owner@creatoros.dev"

            dash = await client.get("/api/v1/dashboard")
            assert dash.status_code == 200
            assert dash.json() == {
                "ideas_in_inbox": 0,
                "projects_research_pending": 0,
                "projects_brief_ready": 0,
                "recent_failed_jobs": 0,
            }

    asyncio.run(run())

"""FastAPI dependencies for DB sessions, Supabase JWT auth, and service resolution."""

from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.errors import UnauthorizedError
from app.core.logging import user_id_ctx
from app.core.security import AuthenticatedPrincipal, SupabaseJWTVerifier
from app.db.models.identity import User, WritingProfile
from app.db.session import get_db_session


def get_jwt_verifier(settings: Annotated[Settings, Depends(get_settings)]) -> SupabaseJWTVerifier:
    return SupabaseJWTVerifier(settings)


async def get_current_user(
    authorization: Annotated[str | None, Header()] = None,
    session: AsyncSession = Depends(get_db_session),
    verifier: SupabaseJWTVerifier = Depends(get_jwt_verifier),
) -> User:
    """Validate Bearer Supabase JWT and sync/load owner User record."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise UnauthorizedError("Missing Bearer authentication token.")
    token = authorization.split(" ", 1)[1].strip()
    principal: AuthenticatedPrincipal = verifier.verify(token)
    user_id_ctx.set(str(principal.user_id))

    user = await session.scalar(select(User).where(User.id == principal.user_id))
    if user is None:
        user = User(
            id=principal.user_id,
            email=principal.email,
            display_name=principal.display_name,
            role="owner",
            is_active=True,
        )
        session.add(user)
        session.add(
            WritingProfile(
                user_id=principal.user_id,
                persona_summary=(
                    "Full-stack software developer sharing practical engineering lessons, "
                    "debugging stories, and architecture trade-offs."
                ),
            )
        )
        await session.commit()
        await session.refresh(user)
    return user

"""Auth endpoints backed by Supabase JWT verification."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.v1.deps import get_current_user
from app.db.models.identity import User

router = APIRouter(prefix="/auth", tags=["auth"])


class AuthMeResponse(BaseModel):
    id: str
    email: str
    display_name: str
    role: str


@router.get("/me", response_model=AuthMeResponse)
async def get_me(current_user: User = Depends(get_current_user)) -> AuthMeResponse:
    """Return authenticated owner profile synchronized from Supabase JWT."""
    return AuthMeResponse(
        id=str(current_user.id),
        email=current_user.email,
        display_name=current_user.display_name,
        role=current_user.role,
    )

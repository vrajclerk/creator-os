"""Supabase JWT verification and symmetric credential encryption helpers."""

import base64
import hashlib
import uuid
from dataclasses import dataclass
from typing import Any

import jwt
from cryptography.fernet import Fernet, InvalidToken
from jwt import PyJWKClient

from app.core.config import Settings
from app.core.errors import UnauthorizedError


@dataclass(frozen=True, slots=True)
class AuthenticatedPrincipal:
    """Verified caller identity extracted from Supabase JWT."""

    user_id: uuid.UUID
    email: str
    display_name: str
    role: str = "owner"


class SupabaseJWTVerifier:
    """Verify Supabase Auth access tokens via JWKS (RS256/ES256) or HS256 secret."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._jwk_client: PyJWKClient | None = None
        if settings.supabase_url:
            jwks_url = f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
            self._jwk_client = PyJWKClient(jwks_url)

    def verify(self, token: str) -> AuthenticatedPrincipal:
        """Decode and validate a Bearer JWT from Supabase Auth."""
        if not token:
            raise UnauthorizedError("Missing authentication token.")

        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            raise UnauthorizedError("Malformed authentication token.") from exc

        alg = header.get("alg", "HS256")
        options = {"verify_aud": bool(self._settings.supabase_jwt_audience)}

        try:
            if alg == "HS256":
                if not self._settings.supabase_jwt_secret:
                    raise UnauthorizedError("Supabase JWT secret is not configured.")
                payload: dict[str, Any] = jwt.decode(
                    token,
                    self._settings.supabase_jwt_secret,
                    algorithms=["HS256"],
                    audience=self._settings.supabase_jwt_audience or None,
                    options=options,
                )
            elif alg in {"RS256", "ES256"}:
                if self._jwk_client is None:
                    raise UnauthorizedError("Supabase URL is not configured for JWKS verification.")
                signing_key = self._jwk_client.get_signing_key_from_jwt(token)
                payload = jwt.decode(
                    token,
                    signing_key.key,
                    algorithms=[alg],
                    audience=self._settings.supabase_jwt_audience or None,
                    options=options,
                )
            else:
                raise UnauthorizedError(f"Unsupported JWT algorithm: {alg}")
        except jwt.PyJWTError as exc:
            raise UnauthorizedError("Invalid or expired authentication token.") from exc

        sub = payload.get("sub")
        email = payload.get("email") or "owner@creatoros.local"
        if not sub:
            raise UnauthorizedError("Token missing subject claim.")

        try:
            user_id = uuid.UUID(str(sub))
        except ValueError as exc:
            raise UnauthorizedError("Token subject must be a valid UUID.") from exc

        user_meta = payload.get("user_metadata") or {}
        display_name = str(user_meta.get("full_name") or user_meta.get("name") or email.split("@")[0])
        return AuthenticatedPrincipal(
            user_id=user_id,
            email=str(email),
            display_name=display_name,
        )


def _derive_fernet_key(settings: Settings) -> bytes:
    raw = settings.credential_encryption_key or settings.app_secret_key
    try:
        decoded = base64.urlsafe_b64decode(raw.encode("utf-8"))
        if len(decoded) == 32:
            return raw.encode("utf-8")
    except Exception:
        pass
    digest = hashlib.sha256(raw.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


class CredentialVault:
    """Encrypt and decrypt integration credentials stored in PostgreSQL."""

    def __init__(self, settings: Settings) -> None:
        self._fernet = Fernet(_derive_fernet_key(settings))

    def encrypt(self, plaintext: str) -> str:
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")

    def decrypt(self, ciphertext: str) -> str:
        try:
            return self._fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
        except InvalidToken as exc:
            raise UnauthorizedError("Stored credential could not be decrypted.") from exc

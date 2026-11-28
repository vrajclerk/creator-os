"""Unit tests for Supabase JWT verification, CredentialVault, logging redaction, and SSRF protection."""

import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import jwt
import pytest

from app.core.config import Settings
from app.core.errors import SSRFBlockedError, UnauthorizedError
from app.core.logging import redact_dict
from app.core.security import CredentialVault, SupabaseJWTVerifier
from app.integrations.research.fetcher import SafeHTTPFetcher, classify_reliability, extract_text_from_html
from app.integrations.research.ssrf import normalize_url, validate_public_url


def _test_settings() -> Settings:
    return Settings(
        app_env="test",
        app_secret_key="super-secret-app-key-for-testing",
        supabase_jwt_secret="test-supabase-jwt-secret-key-at-least-32-bytes",
        supabase_jwt_audience="authenticated",
    )


def test_supabase_jwt_verifier_accepts_valid_hs256_token() -> None:
    settings = _test_settings()
    verifier = SupabaseJWTVerifier(settings)
    user_id = uuid.uuid4()
    token = jwt.encode(
        {
            "sub": str(user_id),
            "email": "dev@example.com",
            "aud": "authenticated",
            "user_metadata": {"full_name": "Dev Owner"},
            "exp": datetime.now(UTC) + timedelta(minutes=15),
        },
        settings.supabase_jwt_secret,
        algorithm="HS256",
    )
    principal = verifier.verify(token)
    assert principal.user_id == user_id
    assert principal.email == "dev@example.com"
    assert principal.display_name == "Dev Owner"


def test_supabase_jwt_verifier_rejects_expired_and_bad_tokens() -> None:
    settings = _test_settings()
    verifier = SupabaseJWTVerifier(settings)
    expired = jwt.encode(
        {
            "sub": str(uuid.uuid4()),
            "aud": "authenticated",
            "exp": datetime.now(UTC) - timedelta(minutes=5),
        },
        settings.supabase_jwt_secret,
        algorithm="HS256",
    )
    with pytest.raises(UnauthorizedError):
        verifier.verify(expired)
    with pytest.raises(UnauthorizedError):
        verifier.verify("not.a.jwt")


def test_credential_vault_roundtrip() -> None:
    vault = CredentialVault(_test_settings())
    ciphertext = vault.encrypt("devto_live_secret_token_123")
    assert "devto_live_secret_token_123" not in ciphertext
    assert vault.decrypt(ciphertext) == "devto_live_secret_token_123"


def test_log_redaction_strips_sensitive_fields() -> None:
    cleaned = redact_dict(
        {
            "provider": "devto",
            "api_key": "secret-123",
            "nested": {"authorization": "Bearer xyz", "status": "ok"},
        }
    )
    assert cleaned["api_key"] == "[REDACTED]"
    assert cleaned["nested"]["authorization"] == "[REDACTED]"
    assert cleaned["nested"]["status"] == "ok"


@pytest.mark.parametrize(
    "blocked_url",
    [
        "http://127.0.0.1/admin",
        "http://localhost:8000/healthz",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.5/internal",
        "http://172.16.0.1/internal",
        "http://192.168.1.1/router",
        "http://[::1]/loopback",
        "file:///etc/passwd",
        "ftp://example.com/file",
        "https://user:pass@example.com/secret",
        "http://myhost.local/service",
    ],
)
def test_ssrf_blocks_dangerous_urls(blocked_url: str) -> None:
    with pytest.raises(SSRFBlockedError):
        validate_public_url(blocked_url, resolver=lambda host, port: ["93.184.216.34"])


def test_ssrf_blocks_dns_resolving_to_private_ip() -> None:
    with pytest.raises(SSRFBlockedError):
        validate_public_url(
            "https://rebind.example.com/docs",
            resolver=lambda host, port: ["10.20.30.40"],
        )


def test_ssrf_blocks_redirect_to_internal_ip() -> None:
    async def run() -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(302, headers={"Location": "http://127.0.0.1:8080/secret"})

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport, follow_redirects=False) as client:
            fetcher = SafeHTTPFetcher(
                resolver=lambda host, port: ["93.184.216.34"],
                http_client=client,
            )
            with pytest.raises(SSRFBlockedError):
                await fetcher.fetch("https://public.example.com/start")

    asyncio.run(run())


def test_url_normalization_and_html_extraction() -> None:
    norm = normalize_url("HTTPS://Docs.Python.org/3/library/asyncio.html/?utm_source=x&ref=top#sec")
    assert norm == "https://docs.python.org/3/library/asyncio.html"
    assert classify_reliability(norm) == "official_docs"

    title, text = extract_text_from_html(
        "<html><head><title>FastAPI Guide</title><script>alert(1)</script></head>"
        "<body><h1>Async</h1><p>Use SKIP LOCKED cleanly.</p></body></html>"
    )
    assert title == "FastAPI Guide"
    assert "alert" not in text
    assert "Use SKIP LOCKED cleanly." in text

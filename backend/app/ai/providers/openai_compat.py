"""OpenAI-compatible, Ollama, and deterministic Mock LLM providers."""

import json
import time
from collections.abc import Callable
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.ai.providers.base import StructuredLLMResult, TextLLMResult, TokenUsage
from app.core.errors import (
    RateLimitError,
    TransientProviderError,
    UnauthorizedError,
    ValidationAppError,
)

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class OpenAICompatibleProvider:
    """OpenAI-compatible / OpenRouter / Ollama chat completions provider."""

    def __init__(
        self,
        *,
        provider_name: str = "openai_compatible",
        base_url: str,
        api_key: str = "",
        default_model: str = "gpt-4o-mini",
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.provider_name = provider_name
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._default_model = default_model
        self._client = http_client

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[SchemaT],
        model: str | None = None,
        temperature: float = 0.3,
        max_tokens: int = 4096,
    ) -> StructuredLLMResult[SchemaT]:
        raw = await self._chat(
            model=model or self._default_model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=True,
        )
        try:
            parsed = response_schema.model_validate_json(raw.content)
        except ValidationError as exc:
            raise ValidationAppError(
                f"{self.provider_name} returned invalid JSON for {response_schema.__name__}.",
                details={"errors": exc.errors()},
            ) from exc

        return StructuredLLMResult(
            parsed=parsed,
            raw_text=raw.content,
            provider=raw.provider,
            model=raw.model,
            latency_ms=raw.latency_ms,
            usage=raw.usage,
            request_id=raw.request_id,
            finish_reason=raw.finish_reason,
        )

    async def generate_text(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        temperature: float = 0.5,
        max_tokens: int = 4096,
    ) -> TextLLMResult:
        return await self._chat(
            model=model or self._default_model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=False,
        )

    async def _chat(
        self,
        *,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
    ) -> TextLLMResult:
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        payload: dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        start = time.monotonic()
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=httpx.Timeout(60.0))
        try:
            response = await client.post(
                f"{self._base_url}/chat/completions", headers=headers, json=payload
            )
        except httpx.HTTPError as exc:
            raise TransientProviderError(f"{self.provider_name} network error: {exc}") from exc
        finally:
            if owns_client:
                await client.aclose()

        latency_ms = int((time.monotonic() - start) * 1000)
        if response.status_code in (401, 403):
            raise UnauthorizedError(f"{self.provider_name} authentication failed.")
        if response.status_code == 429:
            retry_after = int(response.headers.get("Retry-After", "60"))
            raise RateLimitError(
                f"{self.provider_name} rate limited.", retry_after_seconds=retry_after
            )
        if response.status_code >= 500:
            raise TransientProviderError(
                f"{self.provider_name} upstream error ({response.status_code})."
            )
        if response.status_code >= 400:
            raise ValidationAppError(
                f"{self.provider_name} request rejected ({response.status_code})."
            )

        data = response.json()
        choices = data.get("choices") or []
        if not choices:
            raise TransientProviderError(f"{self.provider_name} returned empty choices.")
        content = str((choices[0].get("message") or {}).get("content", "")).strip()
        usage_data = data.get("usage") or {}
        return TextLLMResult(
            content=content,
            provider=self.provider_name,
            model=model,
            latency_ms=latency_ms,
            usage=TokenUsage(
                input_tokens=usage_data.get("prompt_tokens"),
                output_tokens=usage_data.get("completion_tokens"),
                total_tokens=usage_data.get("total_tokens"),
            ),
            request_id=data.get("id"),
            finish_reason=choices[0].get("finish_reason"),
        )


class MockLLMProvider:
    """Deterministic in-memory LLM provider for offline tests and local smoke runs."""

    provider_name = "mock"

    def __init__(
        self,
        structured_handler: Callable[[type[BaseModel], str], BaseModel] | None = None,
    ) -> None:
        self._structured_handler = structured_handler

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[SchemaT],
        model: str | None = None,
        temperature: float = 0.3,
        max_tokens: int = 4096,
    ) -> StructuredLLMResult[SchemaT]:
        if self._structured_handler is not None:
            result = self._structured_handler(response_schema, user_prompt)
            if isinstance(result, response_schema):
                raw = result.model_dump_json()
                return StructuredLLMResult(
                    parsed=result,
                    raw_text=raw,
                    provider=self.provider_name,
                    model=model or "mock-model-v1",
                    latency_ms=5,
                    usage=TokenUsage(input_tokens=120, output_tokens=80, total_tokens=200),
                    finish_reason="STOP",
                )
        # Fallback empty-safe defaults for schemas that support defaults or minimal fields
        default_payload = _build_default_schema_payload(response_schema, user_prompt)
        parsed = response_schema.model_validate(default_payload)
        return StructuredLLMResult(
            parsed=parsed,
            raw_text=json.dumps(default_payload),
            provider=self.provider_name,
            model=model or "mock-model-v1",
            latency_ms=5,
            usage=TokenUsage(input_tokens=100, output_tokens=60, total_tokens=160),
            finish_reason="STOP",
        )

    async def generate_text(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        temperature: float = 0.5,
        max_tokens: int = 4096,
    ) -> TextLLMResult:
        return TextLLMResult(
            content=f"Mock response for: {user_prompt[:120]}",
            provider=self.provider_name,
            model=model or "mock-model-v1",
            latency_ms=5,
            usage=TokenUsage(input_tokens=50, output_tokens=25, total_tokens=75),
            finish_reason="STOP",
        )


def _build_default_schema_payload(schema: type[BaseModel], user_prompt: str) -> dict[str, Any]:
    name = schema.__name__
    if name == "ExtractedClaimsBatch":
        return {
            "claims": [
                {
                    "claim_text": "PostgreSQL supports FOR UPDATE SKIP LOCKED for job queues.",
                    "classification": "opinion",
                    "confidence": 0.75,
                    "source_indices": [0],
                    "notes": "Extracted in mock mode.",
                }
            ]
        }
    if name == "MasterBriefSchema":
        return {
            "topic": "Technical Architecture Lesson",
            "angle": "Practical engineering trade-offs grounded in verified docs",
            "audience": ["backend developers", "full-stack engineers"],
            "content_objective": "educate",
            "technical_depth": "intermediate",
            "key_insights": [
                "Keep architecture modular before splitting services.",
                "Verify claims against primary documentation.",
            ],
            "verified_facts": [],
            "opinions": ["Modular monoliths lower operational overhead for small teams."],
            "personal_experience": {"provided_by_user": False, "details": None},
            "limitations": ["Single-user MVP scope."],
            "keywords": ["fastapi", "postgresql", "architecture"],
            "internal_link_candidates": [],
            "source_ids": [],
        }
    raise ValidationAppError(f"No mock handler registered for {name}: {user_prompt[:60]}")

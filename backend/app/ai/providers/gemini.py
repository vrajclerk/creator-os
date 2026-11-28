"""Gemini REST API provider using httpx and JSON schema validation."""

import json
import time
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


class GeminiProvider:
    """Google Gemini API provider via official generativelanguage REST API."""

    provider_name = "gemini"

    def __init__(
        self,
        *,
        api_key: str,
        default_model: str = "gemini-2.5-flash",
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._api_key = api_key
        self._default_model = default_model
        self._base_url = base_url.rstrip("/")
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
        target_model = model or self._default_model
        raw = await self._call_generate_content(
            model=target_model,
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
                f"Gemini returned invalid structured JSON for {response_schema.__name__}.",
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
        return await self._call_generate_content(
            model=model or self._default_model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=False,
        )

    async def _call_generate_content(
        self,
        *,
        model: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        max_tokens: int,
        json_mode: bool,
    ) -> TextLLMResult:
        if not self._api_key:
            raise UnauthorizedError("GEMINI_API_KEY is not configured.")

        url = f"{self._base_url}/models/{model}:generateContent"
        generation_config: dict[str, Any] = {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        }
        if json_mode:
            generation_config["responseMimeType"] = "application/json"

        payload: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": generation_config,
        }

        start = time.monotonic()
        owns_client = self._client is None
        client = self._client or httpx.AsyncClient(timeout=httpx.Timeout(60.0))
        try:
            response = await client.post(
                url,
                headers={"x-goog-api-key": self._api_key, "Content-Type": "application/json"},
                json=payload,
            )
        except httpx.HTTPError as exc:
            raise TransientProviderError(f"Gemini network error: {exc}") from exc
        finally:
            if owns_client:
                await client.aclose()

        latency_ms = int((time.monotonic() - start) * 1000)

        if response.status_code in (401, 403):
            raise UnauthorizedError("Gemini API authentication failed.")
        if response.status_code == 429:
            retry_after = int(response.headers.get("Retry-After", "60"))
            raise RateLimitError("Gemini API rate limit exceeded.", retry_after_seconds=retry_after)
        if response.status_code >= 500:
            raise TransientProviderError(f"Gemini upstream error ({response.status_code}).")
        if response.status_code >= 400:
            raise ValidationAppError(
                f"Gemini request rejected ({response.status_code}).",
                details={"body": response.text[:500]},
            )

        data = response.json()
        candidates = data.get("candidates") or []
        if not candidates:
            raise TransientProviderError("Gemini response contained no candidates.")
        parts = ((candidates[0].get("content") or {}).get("parts")) or []
        text = "".join(str(p.get("text", "")) for p in parts).strip()
        if json_mode and text.startswith("```"):
            text = text.strip("`").removeprefix("json").strip()
            # Ensure valid JSON string even if wrapped
            json.loads(text)

        usage_meta = data.get("usageMetadata") or {}
        return TextLLMResult(
            content=text,
            provider=self.provider_name,
            model=model,
            latency_ms=latency_ms,
            usage=TokenUsage(
                input_tokens=usage_meta.get("promptTokenCount"),
                output_tokens=usage_meta.get("candidatesTokenCount"),
                total_tokens=usage_meta.get("totalTokenCount"),
            ),
            request_id=response.headers.get("x-request-id"),
            finish_reason=candidates[0].get("finishReason"),
        )

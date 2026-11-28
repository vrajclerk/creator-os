"""Provider-agnostic LLM interfaces and normalized response structures."""

from dataclasses import dataclass, field
from typing import Protocol, TypeVar

from pydantic import BaseModel

SchemaT = TypeVar("SchemaT", bound=BaseModel)


@dataclass(frozen=True, slots=True)
class TokenUsage:
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class TextLLMResult:
    content: str
    provider: str
    model: str
    latency_ms: int
    usage: TokenUsage = field(default_factory=TokenUsage)
    request_id: str | None = None
    finish_reason: str | None = None


@dataclass(frozen=True, slots=True)
class StructuredLLMResult[SchemaT: BaseModel]:
    parsed: SchemaT
    raw_text: str
    provider: str
    model: str
    latency_ms: int
    usage: TokenUsage = field(default_factory=TokenUsage)
    request_id: str | None = None
    finish_reason: str | None = None


class LLMProvider(Protocol):
    """Protocol implemented by all AI inference providers."""

    provider_name: str

    async def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[SchemaT],
        model: str | None = None,
        temperature: float = 0.3,
        max_tokens: int = 4096,
    ) -> StructuredLLMResult[SchemaT]: ...

    async def generate_text(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model: str | None = None,
        temperature: float = 0.5,
        max_tokens: int = 4096,
    ) -> TextLLMResult: ...

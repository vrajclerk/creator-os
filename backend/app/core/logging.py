"""Structured JSON/console logging with correlation context and secret redaction."""

import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

correlation_id_ctx: ContextVar[str | None] = ContextVar("correlation_id", default=None)
job_id_ctx: ContextVar[str | None] = ContextVar("job_id", default=None)
user_id_ctx: ContextVar[str | None] = ContextVar("user_id", default=None)

_SENSITIVE_SUBSTRINGS = ("key", "token", "secret", "password", "authorization", "credential")


def redact_dict(data: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of data with sensitive fields redacted."""
    redacted: dict[str, Any] = {}
    for field, value in data.items():
        if any(marker in field.lower() for marker in _SENSITIVE_SUBSTRINGS):
            redacted[field] = "[REDACTED]"
        elif isinstance(value, dict):
            redacted[field] = redact_dict(value)
        else:
            redacted[field] = value
    return redacted


class StructuredJsonFormatter(logging.Formatter):
    """Render log records as UTC JSON with correlation IDs and redaction."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if cid := correlation_id_ctx.get():
            payload["correlation_id"] = cid
        if jid := job_id_ctx.get():
            payload["job_id"] = jid
        if uid := user_id_ctx.get():
            payload["user_id"] = uid

        extra = getattr(record, "extra_fields", None)
        if isinstance(extra, dict):
            payload.update(redact_dict(extra))

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, default=str)


def configure_logging(app_env: str = "local") -> None:
    """Configure root logger for structured output."""
    handler = logging.StreamHandler(sys.stdout)
    if app_env == "local":
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")
        )
    else:
        handler.setFormatter(StructuredJsonFormatter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(logging.INFO)


def get_logger(name: str) -> logging.Logger:
    """Return a module logger."""
    return logging.getLogger(name)

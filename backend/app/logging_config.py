"""Structured JSON logging via structlog, with PII redaction.

Every log line is a single JSON object. A redaction processor masks emails and obvious
secrets so reasoning traces and request logs never leak PII or keys. Bind a `request_id`
(see the security gate middleware) to correlate everything for one request.
"""

from __future__ import annotations

import logging
import re
import sys
from typing import Any

import structlog

_EMAIL_RE = re.compile(r"([A-Za-z0-9._%+-])[A-Za-z0-9._%+-]*(@[A-Za-z0-9.-]+\.[A-Za-z]{2,})")
_SECRET_KEYS = {"password", "passwordhash", "password_hash", "jwt_secret", "api_key",
                "groq_api_key", "authorization", "token", "secret"}


def _mask_email(value: str) -> str:
    return _EMAIL_RE.sub(r"\1***\2", value)


def _redact_pii(_logger: Any, _name: str, event_dict: dict) -> dict:
    """Redact emails in string values and drop secret-bearing keys."""
    for key in list(event_dict.keys()):
        if key.lower() in _SECRET_KEYS:
            event_dict[key] = "***redacted***"
            continue
        val = event_dict[key]
        if isinstance(val, str) and "@" in val:
            event_dict[key] = _mask_email(val)
    return event_dict


def configure_logging(level: str = "INFO") -> None:
    logging.basicConfig(format="%(message)s", stream=sys.stdout, level=getattr(logging, level))
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            _redact_pii,
            structlog.processors.dict_tracebacks,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(getattr(logging, level)),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str = "app") -> structlog.stdlib.BoundLogger:
    return structlog.get_logger(name)

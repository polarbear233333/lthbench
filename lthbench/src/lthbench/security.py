from __future__ import annotations

import re
from typing import Any


_KEY_PATTERNS = (
    re.compile(r"\bsk-[A-Za-z0-9_-]{12,}\b"),
    re.compile(r"(?i)(api[_-]?key\s*[=:]\s*)[^\s,;]+"),
    re.compile(r"(?i)(authorization\s*:\s*bearer\s+)[^\s,;]+"),
)


def redact_text(value: str, explicit_secret: str | None = None) -> str:
    result = value
    if explicit_secret:
        result = result.replace(explicit_secret, "[REDACTED_API_KEY]")
    for pattern in _KEY_PATTERNS:
        if pattern.groups:
            result = pattern.sub(r"\1[REDACTED_API_KEY]", result)
        else:
            result = pattern.sub("[REDACTED_API_KEY]", result)
    return result


def redact(value: Any, explicit_secret: str | None = None) -> Any:
    if isinstance(value, str):
        return redact_text(value, explicit_secret)
    if isinstance(value, list):
        return [redact(item, explicit_secret) for item in value]
    if isinstance(value, tuple):
        return [redact(item, explicit_secret) for item in value]
    if isinstance(value, dict):
        cleaned: dict[str, Any] = {}
        for key, item in value.items():
            if key.lower() in {"api_key", "apikey", "authorization", "token", "secret"}:
                cleaned[key] = "[REDACTED_API_KEY]"
            else:
                cleaned[key] = redact(item, explicit_secret)
        return cleaned
    return value

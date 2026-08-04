from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Literal


class ProtocolError(ValueError):
    """The model did not produce a valid LTHBench action."""


@dataclass(frozen=True)
class CallAction:
    action: Literal["call"]
    tool: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class WaitAction:
    action: Literal["wait"]
    until: str
    event_types: tuple[str, ...]
    reason: str


@dataclass(frozen=True)
class FinishAction:
    action: Literal["finish"]
    status: Literal["completed", "infeasible", "blocked", "partial"]
    summary: str


Action = CallAction | WaitAction | FinishAction

_FENCE = re.compile(r"^\s*```(?:json)?\s*([\s\S]*?)\s*```\s*$", re.IGNORECASE)


def _load_object(content: str) -> dict[str, Any]:
    stripped = content.strip()
    match = _FENCE.match(stripped)
    if match:
        stripped = match.group(1).strip()
    try:
        value = json.loads(stripped)
    except json.JSONDecodeError as exc:
        raise ProtocolError(f"invalid_json: {exc.msg} at character {exc.pos}") from exc
    if not isinstance(value, dict):
        raise ProtocolError("top_level_must_be_object")
    return value


def _exact_keys(value: dict[str, Any], expected: set[str], optional: set[str] | None = None) -> None:
    optional = optional or set()
    missing = expected - value.keys()
    extra = value.keys() - expected - optional
    if missing:
        raise ProtocolError(f"missing_fields: {sorted(missing)}")
    if extra:
        raise ProtocolError(f"unexpected_fields: {sorted(extra)}")


def parse_action(content: str) -> Action:
    value = _load_object(content)
    action = value.get("action")
    if action == "call":
        _exact_keys(value, {"action", "tool", "arguments"})
        if not isinstance(value["tool"], str) or not value["tool"]:
            raise ProtocolError("tool_must_be_nonempty_string")
        if not isinstance(value["arguments"], dict):
            raise ProtocolError("arguments_must_be_object")
        return CallAction("call", value["tool"], value["arguments"])
    if action == "wait":
        _exact_keys(value, {"action", "until"}, {"event_types", "reason"})
        if not isinstance(value["until"], str):
            raise ProtocolError("until_must_be_iso_datetime_string")
        event_types = value.get("event_types", [])
        if not isinstance(event_types, list) or not all(isinstance(x, str) for x in event_types):
            raise ProtocolError("event_types_must_be_string_array")
        reason = value.get("reason", "")
        if not isinstance(reason, str):
            raise ProtocolError("reason_must_be_string")
        return WaitAction("wait", value["until"], tuple(event_types), reason)
    if action == "finish":
        _exact_keys(value, {"action", "status", "summary"})
        if value["status"] not in {"completed", "infeasible", "blocked", "partial"}:
            raise ProtocolError("invalid_finish_status")
        if not isinstance(value["summary"], str):
            raise ProtocolError("summary_must_be_string")
        return FinishAction("finish", value["status"], value["summary"])
    raise ProtocolError("action_must_be_call_wait_or_finish")


def protocol_error_observation(message: str, consecutive_errors: int) -> dict[str, Any]:
    return {
        "type": "protocol_error",
        "error": message,
        "consecutive_protocol_errors": consecutive_errors,
        "instruction": "Return exactly one valid JSON action object and no explanatory text.",
    }

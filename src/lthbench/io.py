from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .security import redact
from .types import EpisodeResult


def append_result(path: str | Path, result: EpisodeResult) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(redact(result.to_dict()), ensure_ascii=False, sort_keys=True) + "\n")
        handle.flush()


def read_results(path: str | Path) -> list[dict[str, Any]]:
    source = Path(path)
    if not source.exists():
        return []
    rows: list[dict[str, Any]] = []
    with source.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSONL at line {line_number}: {exc}") from exc
            if not isinstance(value, dict):
                raise ValueError(f"JSONL line {line_number} is not an object")
            rows.append(value)
    return rows


def write_json(path: str | Path, value: Any) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(redact(value), handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")
    temporary.replace(destination)


def load_config(path: str | Path | None) -> dict[str, Any]:
    if path is None:
        return {}
    source = Path(path)
    text = source.read_text(encoding="utf-8")
    if source.suffix.lower() == ".json":
        value = json.loads(text)
    else:
        try:
            import yaml
        except ImportError as exc:
            raise RuntimeError("YAML config requires `pip install -e '.[yaml]'`") from exc
        value = yaml.safe_load(text)
    if not isinstance(value, dict):
        raise ValueError("config must contain an object")
    def credential_paths(item: Any, prefix: str = "") -> list[str]:
        found: list[str] = []
        if isinstance(item, dict):
            for key, child in item.items():
                path_key = f"{prefix}.{key}" if prefix else str(key)
                normalized = str(key).lower().replace("-", "_")
                if normalized in {"api_key", "apikey", "token", "secret", "authorization"}:
                    found.append(path_key)
                found.extend(credential_paths(child, path_key))
        elif isinstance(item, list):
            for index, child in enumerate(item):
                found.extend(credential_paths(child, f"{prefix}[{index}]"))
        return found

    forbidden = credential_paths(value)
    if forbidden:
        raise ValueError(
            "credentials are forbidden in config; use LTHBENCH_API_KEY "
            f"(found: {', '.join(forbidden)})"
        )
    return value

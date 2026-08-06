"""Migrate unified-suite result IDs after public task ID normalization."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path


ID_RE = re.compile(r"^final-(\d{3})(?:-|$)")


def migrate(source: str | Path, destination: str | Path) -> int:
    source_path, destination_path = Path(source), Path(destination)
    rows = []
    with source_path.open("r", encoding="utf-8-sig") as handle:
        for line_number, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            row = json.loads(line)
            match = ID_RE.match(str(row.get("task_id", "")))
            if not match:
                raise ValueError(f"line {line_number}: unsupported task_id {row.get('task_id')!r}")
            row["task_id"] = f"final-{match.group(1)}"
            rows.append(row)
    ids = [row["task_id"] for row in rows]
    if len(rows) != 120 or len(set(ids)) != 120:
        raise ValueError(f"expected 120 unique rows, got {len(rows)} rows and {len(set(ids))} IDs")
    with destination_path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    return len(rows)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: python -m lthbench.migrate_results SOURCE DESTINATION")
    print(f"migrated {migrate(sys.argv[1], sys.argv[2])} rows")

from __future__ import annotations

import csv
import html
import json
from pathlib import Path
from typing import Any

from .scoring import aggregate_results


def add_estimated_cost(summary: dict[str, Any], pricing: dict[str, Any] | None) -> None:
    if not pricing:
        return
    for model, metrics in summary["models"].items():
        entry = pricing.get(model)
        if not isinstance(entry, dict):
            continue
        input_rate = float(entry.get("input_per_million", 0.0))
        output_rate = float(entry.get("output_per_million", 0.0))
        metrics["estimated_cost"] = (
            metrics["input_tokens"] * input_rate + metrics["output_tokens"] * output_rate
        ) / 1_000_000


def write_csv(path: str | Path, results: list[dict[str, Any]]) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "model",
        "task_id",
        "success",
        "step_score",
        "domain",
        "horizon",
        "motif",
        "risk_level",
        "terminal_reason",
        "effective_model",
        "infrastructure_error",
        "input_tokens",
        "output_tokens",
        "latency_seconds",
        "decisions",
        "tool_calls",
        "waits",
        "invalid_tool_calls",
        "redundant_polls",
        "protocol_errors",
        "missed_deadline",
        "required_tools",
        "completed_required_tools",
        "missing_required_tools",
        "required_tool_completion_rate",
        "memory_writes",
        "memory_rewrites",
        "repeat_contacts",
        "long_memory_notes",
        "required_tool_completed_before_quote_rate",
        "required_tool_late_completion_rate",
    ]
    with destination.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for result in results:
            row = {key: result.get(key) for key in fields}
            row["input_tokens"] = result.get("usage", {}).get("input_tokens", 0)
            row["output_tokens"] = result.get("usage", {}).get("output_tokens", 0)
            row["decisions"] = result.get("metrics", {}).get("decisions", 0)
            row["tool_calls"] = result.get("metrics", {}).get("tool_calls", 0)
            row["waits"] = result.get("metrics", {}).get("waits", 0)
            row["invalid_tool_calls"] = result.get("metrics", {}).get(
                "invalid_tool_calls", 0
            )
            row["redundant_polls"] = result.get("metrics", {}).get(
                "redundant_polls", 0
            )
            row["protocol_errors"] = result.get("metrics", {}).get(
                "protocol_errors", 0
            )
            row["missed_deadline"] = result.get("metrics", {}).get(
                "missed_deadline", False
            )
            row["required_tools"] = "|".join(
                result.get("metrics", {}).get("required_tools", [])
            )
            row["completed_required_tools"] = "|".join(
                result.get("metrics", {}).get("completed_required_tools", [])
            )
            row["missing_required_tools"] = "|".join(
                result.get("metrics", {}).get("missing_required_tools", [])
            )
            row["required_tool_completion_rate"] = result.get("metrics", {}).get(
                "required_tool_completion_rate", 1.0
            )
            row["memory_writes"] = result.get("metrics", {}).get("memory_writes", 0)
            row["memory_rewrites"] = result.get("metrics", {}).get(
                "memory_rewrites", 0
            )
            row["repeat_contacts"] = result.get("metrics", {}).get(
                "repeat_contacts", 0
            )
            row["long_memory_notes"] = result.get("metrics", {}).get(
                "long_memory_notes", 0
            )
            row["required_tool_completed_before_quote_rate"] = result.get(
                "metrics", {}
            ).get("required_tool_completed_before_quote_rate", 1.0)
            row["required_tool_late_completion_rate"] = result.get(
                "metrics", {}
            ).get("required_tool_late_completion_rate", 0.0)
            writer.writerow(row)


def render_html(summary: dict[str, Any]) -> str:
    rows: list[str] = []
    for model, metrics in summary.get("models", {}).items():
        abilities = ", ".join(
            f"{html.escape(name)}={value:.3f}"
            for name, value in metrics.get("ability_scores", {}).items()
        )
        cost = metrics.get("estimated_cost")
        cost_text = f"${cost:.4f}" if isinstance(cost, (int, float)) else "n/a"
        tooling = metrics.get("tooling", {})
        required_tooling = metrics.get("required_tooling", {})
        top_tools = ", ".join(
            f"{html.escape(name)}={count}"
            for name, count in tooling.get("top_tools", [])[:5]
        )
        missing_required = ", ".join(
            f"{html.escape(name)}={count}"
            for name, count in required_tooling.get(
                "top_missing_required_tools", []
            )[:5]
        )
        rows.append(
            "<tr>"
            f"<td>{html.escape(model)}</td>"
            f"<td>{metrics['success_at_1']:.3f}</td>"
            f"<td>{metrics['hard_success_rate']:.3f}</td>"
            f"<td>{metrics['complex_success_rate']:.3f}</td>"
            f"<td>{metrics['mean_step_score']:.3f}</td>"
            f"<td>{metrics['api_completion_rate']:.3f}</td>"
            f"<td>{metrics['mean_decisions']:.2f}</td>"
            f"<td>{metrics['mean_tool_calls']:.2f}</td>"
            f"<td>{metrics['mean_invalid_tool_calls']:.2f}</td>"
            f"<td>{metrics['tokens_per_success']:.1f}</td>"
            f"<td>{metrics['mean_memory_writes']:.2f}</td>"
            f"<td>{metrics['mean_memory_rewrites']:.2f}</td>"
            f"<td>{metrics['mean_repeat_contacts']:.2f}</td>"
            f"<td>{metrics['mean_long_memory_notes']:.2f}</td>"
            f"<td>{tooling.get('unique_tools_used', 0)}</td>"
            f"<td>{tooling.get('tool_coverage_rate', 0.0):.3f}</td>"
            f"<td>{tooling.get('mean_distinct_tools_per_episode', 0.0):.2f}</td>"
            f"<td>{tooling.get('tool_revisit_rate', 0.0):.3f}</td>"
            f"<td>{tooling.get('tool_loop_rate', 0.0):.3f}</td>"
            f"<td>{required_tooling.get('mean_required_tool_completion_rate', 0.0):.3f}</td>"
            f"<td>{required_tooling.get('required_tool_completed_before_quote_rate', 0.0):.3f}</td>"
            f"<td>{required_tooling.get('required_tool_late_completion_rate', 0.0):.3f}</td>"
            f"<td>{required_tooling.get('required_tool_gap_rate', 0.0):.3f}</td>"
            f"<td>{html.escape(top_tools)}</td>"
            f"<td>{html.escape(missing_required)}</td>"
            f"<td>{html.escape(abilities)}</td>"
            f"<td>{cost_text}</td>"
            "</tr>"
        )
    payload = html.escape(json.dumps(summary, ensure_ascii=False, indent=2))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>LTHBench report</title>
<style>body{{font-family:system-ui;margin:2rem;max-width:1200px}}table{{border-collapse:collapse;width:100%}}
th,td{{border:1px solid #ccc;padding:.5rem;text-align:left}}th{{background:#f3f3f3}}pre{{white-space:pre-wrap}}</style>
</head><body><h1>LTHBench</h1><table><thead><tr><th>Model</th><th>Success@1</th>
<th>Hard Success</th><th>Complex Success</th><th>Step score</th><th>API completion</th>
<th>Mean decisions</th><th>Mean tool calls</th><th>Mean invalid calls</th><th>Tokens / success</th>
<th>Mem writes</th><th>Mem rewrites</th><th>Repeat contacts</th><th>Long mem notes</th>
<th>Unique tools</th><th>Tool coverage</th><th>Distinct tools / ep</th><th>Tool revisit</th><th>Tool loop</th>
<th>Required tool completion</th><th>Before quote</th><th>Late completion</th><th>Required tool gap</th>
<th>Top tools</th><th>Top missing required</th>
<th>Abilities</th><th>Estimated cost</th></tr></thead>
<tbody>{''.join(rows)}</tbody></table><h2>Machine-readable summary</h2><pre>{payload}</pre></body></html>"""


def build_report(
    results: list[dict[str, Any]], output_dir: str | Path, pricing: dict[str, Any] | None = None
) -> dict[str, Any]:
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    summary = aggregate_results(results)
    add_estimated_cost(summary, pricing)
    from .io import write_json

    write_json(destination / "summary.json", summary)
    write_csv(destination / "episodes.csv", results)
    (destination / "report.html").write_text(render_html(summary), encoding="utf-8")
    return summary

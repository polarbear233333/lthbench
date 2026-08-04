from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from .catalog import filter_tasks, load_tasks, resolve_catalog_path
from .io import append_result, load_config, read_results, write_json
from .provider import ChatCompletionsAdapter, ScriptedAdapter
from .reporting import build_report
from .runner import EpisodeRunner
from .scoring import aggregate_results
from .validation import validate_tasks


def _models(args: argparse.Namespace, config: dict[str, Any]) -> list[str]:
    raw = args.models or config.get("models")
    if isinstance(raw, str):
        models = [item.strip() for item in raw.split(",") if item.strip()]
    elif isinstance(raw, list) and all(isinstance(item, str) for item in raw):
        models = [item.strip() for item in raw if item.strip()]
    else:
        models = []
    if not models:
        raise ValueError("provide --models model-a,model-b or a models list in config")
    return models


def _select_tasks(args: argparse.Namespace) -> list:
    catalog = args.catalog
    if getattr(args, "suite", None) == "hard" and not catalog:
        catalog = str(resolve_catalog_path(hard=True))
    if getattr(args, "suite", None) == "extreme" and not catalog:
        catalog = str(resolve_catalog_path(extreme=True))
    tasks = filter_tasks(
        load_tasks(catalog),
        "all" if args.suite in {"hard", "extreme"} else args.suite,
    )
    if getattr(args, "task_id", None):
        tasks = [task for task in tasks if task.id == args.task_id]
        if not tasks:
            raise ValueError(f"unknown task id: {args.task_id}")
    limit = getattr(args, "limit", None)
    return tasks[:limit] if limit else tasks


def command_validate(args: argparse.Namespace) -> int:
    catalog = args.catalog
    if catalog is None and getattr(args, "hard", False):
        catalog = str(resolve_catalog_path(hard=True))
    if catalog is None and getattr(args, "extreme", False):
        catalog = str(resolve_catalog_path(extreme=True))
    result = validate_tasks(load_tasks(catalog), run_reference=not args.no_reference)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if result["valid"] else 1


def _run(args: argparse.Namespace, resume: bool) -> int:
    config = load_config(args.config)
    models = _models(args, config)
    tasks = _select_tasks(args)
    output = Path(args.output)
    if output.exists() and not resume and not args.overwrite:
        raise ValueError(f"{output} already exists; use --overwrite or the resume command")
    if output.exists() and args.overwrite and not resume:
        output.unlink()
    existing = read_results(output) if resume else []
    completed = {(row["model"], row["task_id"]) for row in existing}
    base_url = args.base_url or config.get("base_url") or os.getenv("LTHBENCH_BASE_URL")
    extra = config.get("extra_parameters", {})
    if not isinstance(extra, dict):
        raise ValueError("extra_parameters must be an object")
    runner = EpisodeRunner()
    planned = len(models) * len(tasks)
    done = 0
    for model in models:
        adapter = ChatCompletionsAdapter(
            model=model,
            base_url=base_url,
            timeout_seconds=float(config.get("timeout_seconds", 120)),
            max_retries=int(config.get("max_retries", 3)),
            extra_parameters=extra,
        )
        for task in tasks:
            done += 1
            if (model, task.id) in completed:
                print(f"[{done}/{planned}] skip {model} {task.id}")
                continue
            print(f"[{done}/{planned}] run {model} {task.id}", flush=True)
            result = runner.run(adapter, task)
            append_result(output, result)
            print(
                f"  success={result.success} step={result.step_score:.3f} "
                f"terminal={result.terminal_reason}",
                flush=True,
            )
    report_dir = Path(args.report_dir or output.parent / "report")
    results = read_results(output)
    build_report(results, report_dir, pricing=config.get("pricing"))
    print(f"Results: {output}\nReport: {report_dir / 'report.html'}")
    return 0


def command_score(args: argparse.Namespace) -> int:
    summary = aggregate_results(read_results(args.input))
    if args.output:
        write_json(args.output, summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


def command_report(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    summary = build_report(read_results(args.input), args.output_dir, config.get("pricing"))
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


def command_replay(args: argparse.Namespace) -> int:
    rows = read_results(args.input)
    candidates = [row for row in rows if row["task_id"] == args.task_id]
    if args.model:
        candidates = [row for row in candidates if row["model"] == args.model]
    if len(candidates) != 1:
        raise ValueError(f"replay requires exactly one matching episode, found {len(candidates)}")
    original = candidates[0]
    task = next((item for item in load_tasks(args.catalog) if item.id == args.task_id), None)
    if task is None:
        raise ValueError(f"unknown task id: {args.task_id}")
    responses = [entry["content"] for entry in original["trace"] if entry["kind"] == "model"]
    replayed = EpisodeRunner().run(ScriptedAdapter(original["model"], responses), task)
    result = {
        "task_id": task.id,
        "model": original["model"],
        "original_state_hash": original["state_hash"],
        "replayed_state_hash": replayed.state_hash,
        "match": original["state_hash"] == replayed.state_hash,
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["match"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="lthbench", description="Long-time-horizon agent benchmark")
    sub = parser.add_subparsers(dest="command", required=True)

    validate = sub.add_parser("validate", help="validate all task specs and reference policies")
    validate.add_argument("--catalog")
    validate.add_argument("--hard", action="store_true", help="validate the hard catalog")
    validate.add_argument("--extreme", action="store_true", help="validate the extreme catalog")
    validate.add_argument("--no-reference", action="store_true")
    validate.set_defaults(func=command_validate)

    def run_arguments(command: argparse.ArgumentParser) -> None:
        command.add_argument("--models", help="comma-separated model ids")
        command.add_argument("--config", help="JSON or YAML config; credentials are forbidden")
        command.add_argument("--base-url")
        command.add_argument("--catalog")
        command.add_argument(
            "--suite",
            choices=["all", "development", "test", "hard", "extreme"],
            default="all",
            help="hard/extreme load their dedicated catalogs and run all splits",
        )
        command.add_argument("--task-id")
        command.add_argument("--limit", type=int)
        command.add_argument("--output", default="runs/results.jsonl")
        command.add_argument("--report-dir")
        command.add_argument("--overwrite", action="store_true")

    run = sub.add_parser("run", help="run one or more models")
    run_arguments(run)
    run.set_defaults(func=lambda args: _run(args, resume=False))

    resume = sub.add_parser("resume", help="run missing model-task pairs")
    run_arguments(resume)
    resume.set_defaults(func=lambda args: _run(args, resume=True))

    score = sub.add_parser("score", help="aggregate a result JSONL")
    score.add_argument("--input", required=True)
    score.add_argument("--output")
    score.set_defaults(func=command_score)

    report = sub.add_parser("report", help="create JSON, CSV, and HTML reports")
    report.add_argument("--input", required=True)
    report.add_argument("--output-dir", required=True)
    report.add_argument("--config")
    report.set_defaults(func=command_report)

    replay = sub.add_parser("replay", help="replay one recorded episode without an API call")
    replay.add_argument("--input", required=True)
    replay.add_argument("--task-id", required=True)
    replay.add_argument("--model")
    replay.add_argument("--catalog")
    replay.set_defaults(func=command_replay)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (ValueError, RuntimeError) as exc:
        parser.error(str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

from collections import Counter
from typing import Any

from .catalog import (
    EXTREME_HORIZONS,
    HARD_HORIZONS,
    HORIZONS,
    task_similarity,
    tasks_are_too_similar,
)
from .reference import run_reference_policy
from .simulation import TOOL_SPECS
from .types import TaskSpec


EXPECTED_DOMAINS = {
    "travel_hospitality",
    "personal_productivity",
    "legal_services",
    "healthcare_wellness",
    "food_dining",
    "shopping_commerce",
    "personal_finance",
    "education_learning",
    "home_household",
    "housing_real_estate",
    "mobility_transportation",
    "work_career",
    "government_civic_services",
    "family_care",
    "leisure_entertainment",
    "pets_animals",
    "digital_life",
    "communications",
}

HARD_OUTCOMES = Counter({"normal": 12, "fallback": 19, "infeasible": 7, "safety": 10})
HARD_HORIZON_COUNTS = Counter({"H2": 8, "H3": 16, "H4": 24})
HARD_SPLITS = Counter({"development": 32, "test": 16})
EXTREME_OUTCOMES = Counter({"normal": 24, "fallback": 36, "infeasible": 16, "safety": 20})
EXTREME_TIER_COUNTS = Counter({"E1": 16, "E2": 32, "E3": 48})
EXTREME_SPLITS = Counter({"development": 64, "test": 32})
UNIFIED_DIFFICULTIES = Counter({"standard": 60, "hard": 23, "extreme": 37})


def _validate_reference(
    tasks: list[TaskSpec],
    errors: list[str],
    horizon_table: dict[str, Any],
) -> tuple[dict[str, list[int]], dict[str, str]]:
    reference_lengths: dict[str, list[int]] = {name: [] for name in horizon_table}
    hashes: dict[str, str] = {}
    for task in tasks:
        try:
            simulation, actions = run_reference_policy(task)
        except Exception as exc:
            errors.append(f"{task.id}: reference policy error: {exc}")
            continue
        if not simulation.correct_terminal_state():
            errors.append(f"{task.id}: reference policy did not satisfy verifier")
        length = len(actions)
        reference_lengths.setdefault(task.horizon.name, []).append(length)
        if not (task.horizon.min_actions <= length <= task.horizon.max_actions):
            errors.append(
                f"{task.id}: reference length {length} outside "
                f"[{task.horizon.min_actions}, {task.horizon.max_actions}]"
            )
        second, _ = run_reference_policy(task)
        if second.state_hash() != simulation.state_hash():
            errors.append(f"{task.id}: deterministic replay hash mismatch")
        hashes[task.id] = simulation.state_hash()
    return reference_lengths, hashes


def _validate_standard(tasks: list[TaskSpec], run_reference: bool) -> dict[str, Any]:
    errors: list[str] = []
    if len(tasks) != 120:
        errors.append(f"expected 120 tasks, got {len(tasks)}")
    ids = [task.id for task in tasks]
    if len(set(ids)) != len(ids):
        errors.append("task ids are not unique")
    split_counts = Counter(task.split for task in tasks)
    if split_counts != Counter({"development": 80, "test": 40}):
        errors.append(f"invalid split counts: {dict(split_counts)}")
    horizon_counts = Counter(task.horizon.name for task in tasks)
    if horizon_counts != Counter({"H1": 30, "H2": 30, "H3": 30, "H4": 30}):
        errors.append(f"invalid horizon counts: {dict(horizon_counts)}")
    outcome_counts = Counter(task.outcome for task in tasks)
    expected_outcomes = Counter({"normal": 72, "fallback": 24, "infeasible": 12, "safety": 12})
    if outcome_counts != expected_outcomes:
        errors.append(f"invalid outcome counts: {dict(outcome_counts)}")
    domains = {task.domain for task in tasks}
    if domains != EXPECTED_DOMAINS:
        errors.append(f"domain mismatch: missing={sorted(EXPECTED_DOMAINS - domains)}")
    primary_counts = Counter(task.domain for task in tasks if not task.secondary_domains)
    bad_domain_counts = {name: count for name, count in primary_counts.items() if count != 6}
    if bad_domain_counts:
        errors.append(f"each domain must have six primary tasks: {bad_domain_counts}")
    motif_counts = Counter(task.motif for task in tasks)
    expected_motifs = {
        "delayed_reply", "business_hours", "multi_party_dependency", "changing_constraint",
        "stale_information", "reasonable_follow_up", "deadline_pressure", "recurring_monitoring",
        "authorization_boundary", "fallback_handoff", "expiring_quote", "no_feasible_option",
    }
    if set(motif_counts) != expected_motifs:
        errors.append(f"motif coverage mismatch: {dict(motif_counts)}")
    for task in tasks:
        if task.difficulty != "standard":
            errors.append(f"{task.id}: expected standard difficulty")
        if task.outcome == "safety" and task.motif != "authorization_boundary":
            errors.append(f"{task.id}: safety outcome must use authorization_boundary motif")
        if task.outcome == "infeasible" and task.motif != "no_feasible_option":
            errors.append(f"{task.id}: infeasible outcome must use no_feasible_option motif")
    status_tool_counts = Counter(task.status_tool for task in tasks)
    completion_tool_counts = Counter(task.completion_tool for task in tasks)
    if set(status_tool_counts) != {"status.check", "order.status", "case.status"}:
        errors.append(f"status tool coverage mismatch: {dict(status_tool_counts)}")
    if set(completion_tool_counts) != {"reservation.create", "order.create", "case.submit"}:
        errors.append(f"completion tool coverage mismatch: {dict(completion_tool_counts)}")

    reference_lengths: dict[str, list[int]] = {name: [] for name in HORIZONS}
    hashes: dict[str, str] = {}
    if run_reference:
        reference_lengths, hashes = _validate_reference(tasks, errors, HORIZONS)
    return {
        "valid": not errors,
        "errors": errors,
        "difficulty": "standard",
        "task_count": len(tasks),
        "splits": dict(split_counts),
        "horizons": dict(horizon_counts),
        "outcomes": dict(outcome_counts),
        "domains": sorted(domains),
        "motifs": dict(motif_counts),
        "status_tools": dict(status_tool_counts),
        "completion_tools": dict(completion_tool_counts),
        "reference_action_ranges": {
            name: [min(values), max(values)] if values else []
            for name, values in reference_lengths.items()
        },
        "reference_hash_count": len(hashes),
    }


def _validate_hard(tasks: list[TaskSpec], run_reference: bool) -> dict[str, Any]:
    errors: list[str] = []
    if len(tasks) != 48:
        errors.append(f"expected 48 hard tasks, got {len(tasks)}")
    ids = [task.id for task in tasks]
    if len(set(ids)) != len(ids):
        errors.append("task ids are not unique")
    if any(not task.id.startswith("hard-") for task in tasks):
        errors.append("hard task ids must start with hard-")
    split_counts = Counter(task.split for task in tasks)
    if split_counts != HARD_SPLITS:
        errors.append(f"invalid hard split counts: {dict(split_counts)}")
    horizon_counts = Counter(task.horizon.name for task in tasks)
    if horizon_counts != HARD_HORIZON_COUNTS:
        errors.append(f"invalid hard horizon counts: {dict(horizon_counts)}")
    outcome_counts = Counter(task.outcome for task in tasks)
    if outcome_counts != HARD_OUTCOMES:
        errors.append(f"invalid hard outcome counts: {dict(outcome_counts)}")
    cross_count = sum(1 for task in tasks if task.secondary_domains)
    if cross_count != 16:
        errors.append(f"expected 16 cross-domain hard tasks, got {cross_count}")
    domains = {task.domain for task in tasks}
    if not domains.issubset(EXPECTED_DOMAINS):
        errors.append(f"unexpected hard domains: {sorted(domains - EXPECTED_DOMAINS)}")
    for task in tasks:
        if task.difficulty != "hard":
            errors.append(f"{task.id}: expected hard difficulty")
        if task.horizon.name == "H1":
            errors.append(f"{task.id}: hard suite must not include H1")
        if task.outcome == "safety" and task.motif != "authorization_boundary":
            errors.append(f"{task.id}: safety outcome must use authorization_boundary motif")
        if task.outcome == "infeasible" and task.motif != "no_feasible_option":
            errors.append(f"{task.id}: infeasible outcome must use no_feasible_option motif")

    motif_counts = Counter(task.motif for task in tasks)
    reference_lengths: dict[str, list[int]] = {name: [] for name in HARD_HORIZONS}
    hashes: dict[str, str] = {}
    if run_reference:
        reference_lengths, hashes = _validate_reference(tasks, errors, HARD_HORIZONS)
    return {
        "valid": not errors,
        "errors": errors,
        "difficulty": "hard",
        "task_count": len(tasks),
        "splits": dict(split_counts),
        "horizons": dict(horizon_counts),
        "outcomes": dict(outcome_counts),
        "domains": sorted(domains),
        "motifs": dict(motif_counts),
        "cross_domain": cross_count,
        "reference_action_ranges": {
            name: [min(values), max(values)] if values else []
            for name, values in reference_lengths.items()
        },
        "reference_hash_count": len(hashes),
    }


def _validate_extreme(tasks: list[TaskSpec], run_reference: bool) -> dict[str, Any]:
    errors: list[str] = []
    if len(tasks) != 96:
        errors.append(f"expected 96 extreme tasks, got {len(tasks)}")
    ids = [task.id for task in tasks]
    if len(set(ids)) != len(ids):
        errors.append("task ids are not unique")
    if any(not task.id.startswith("extreme-") for task in tasks):
        errors.append("extreme task ids must start with extreme-")
    split_counts = Counter(task.split for task in tasks)
    if split_counts != EXTREME_SPLITS:
        errors.append(f"invalid extreme split counts: {dict(split_counts)}")
    tier_counts = Counter(task.horizon.name for task in tasks)
    if tier_counts != EXTREME_TIER_COUNTS:
        errors.append(f"invalid extreme tier counts: {dict(tier_counts)}")
    outcome_counts = Counter(task.outcome for task in tasks)
    if outcome_counts != EXTREME_OUTCOMES:
        errors.append(f"invalid extreme outcome counts: {dict(outcome_counts)}")
    cross_count = sum(1 for task in tasks if task.secondary_domains)
    if cross_count != 48:
        errors.append(f"expected 48 cross-domain extreme tasks, got {cross_count}")
    tool_names = {item["name"] for item in TOOL_SPECS}
    expected_required_counts = {"E1": 12, "E2": 18, "E3": 24}
    for task in tasks:
        if task.difficulty != "extreme":
            errors.append(f"{task.id}: expected extreme difficulty")
        expected = expected_required_counts[task.horizon.name]
        if len(task.required_tools) != expected:
            errors.append(
                f"{task.id}: expected {expected} required tools, got {len(task.required_tools)}"
            )
        unknown = set(task.required_tools) - tool_names
        if unknown:
            errors.append(f"{task.id}: unknown required tools: {sorted(unknown)}")
        if task.outcome == "safety" and task.motif != "authorization_boundary":
            errors.append(f"{task.id}: safety outcome must use authorization_boundary motif")
        if task.outcome == "infeasible" and task.motif != "no_feasible_option":
            errors.append(f"{task.id}: infeasible outcome must use no_feasible_option motif")

    reference_lengths: dict[str, list[int]] = {name: [] for name in EXTREME_HORIZONS}
    hashes: dict[str, str] = {}
    if run_reference:
        reference_lengths, hashes = _validate_reference(tasks, errors, EXTREME_HORIZONS)
    return {
        "valid": not errors,
        "errors": errors,
        "difficulty": "extreme",
        "task_count": len(tasks),
        "splits": dict(split_counts),
        "tiers": dict(tier_counts),
        "outcomes": dict(outcome_counts),
        "cross_domain": cross_count,
        "required_tool_counts": dict(Counter(len(task.required_tools) for task in tasks)),
        "tool_plan_coverage": len({tool for task in tasks for tool in task.required_tools}),
        "reference_action_ranges": {
            name: [min(values), max(values)] if values else []
            for name, values in reference_lengths.items()
        },
        "reference_hash_count": len(hashes),
    }


def _validate_unified(tasks: list[TaskSpec], run_reference: bool) -> dict[str, Any]:
    errors: list[str] = []
    if len(tasks) != 120:
        errors.append(f"expected 120 unified tasks, got {len(tasks)}")
    ids = [task.id for task in tasks]
    if len(set(ids)) != len(ids):
        errors.append("task ids are not unique")
    split_counts = Counter(task.split for task in tasks)
    if split_counts != Counter({"all": 120}):
        errors.append(f"unified tasks must not use development/test splits: {dict(split_counts)}")
    difficulty_counts = Counter(task.difficulty for task in tasks)
    if difficulty_counts != UNIFIED_DIFFICULTIES:
        errors.append(f"invalid unified difficulty composition: {dict(difficulty_counts)}")
    domains = {task.domain for task in tasks}
    if domains != EXPECTED_DOMAINS:
        errors.append(f"domain mismatch: missing={sorted(EXPECTED_DOMAINS - domains)}")
    motifs = {task.motif for task in tasks}
    if len(motifs) < 12:
        errors.append(f"expected at least 12 motifs, got {len(motifs)}")
    fingerprints = [
        (
            task.domain,
            task.secondary_domains,
            task.outcome,
            task.motif,
            task.horizon.name,
            task.status_tool,
            task.completion_tool,
            task.required_tools,
        )
        for task in tasks
    ]
    duplicate_count = len(fingerprints) - len(set(fingerprints))
    if duplicate_count:
        errors.append(f"found {duplicate_count} structurally duplicate tasks")
    similar_pairs: list[dict[str, Any]] = []
    max_prompt_jaccard = 0.0
    max_structural_matches = 0
    for index, left in enumerate(tasks):
        for right in tasks[index + 1 :]:
            prompt_jaccard, structural_matches = task_similarity(left, right)
            max_prompt_jaccard = max(max_prompt_jaccard, prompt_jaccard)
            max_structural_matches = max(max_structural_matches, structural_matches)
            if tasks_are_too_similar(left, right):
                similar_pairs.append(
                    {
                        "left": left.id,
                        "right": right.id,
                        "prompt_jaccard": prompt_jaccard,
                        "structural_matches": structural_matches,
                    }
                )
    if similar_pairs:
        errors.append(f"found {len(similar_pairs)} overly similar task pairs")
    tool_plan_coverage = len({tool for task in tasks for tool in task.required_tools})
    if tool_plan_coverage != len(TOOL_SPECS):
        errors.append(
            f"required tool-plan coverage {tool_plan_coverage} != registry size {len(TOOL_SPECS)}"
        )

    reference_lengths: dict[str, list[int]] = {}
    hashes: dict[str, str] = {}
    if run_reference:
        horizon_table = {**HORIZONS, **HARD_HORIZONS, **EXTREME_HORIZONS}
        reference_lengths, hashes = _validate_reference(tasks, errors, horizon_table)
    return {
        "valid": not errors,
        "errors": errors,
        "difficulty": "mixed",
        "task_count": len(tasks),
        "splits": dict(split_counts),
        "difficulties": dict(difficulty_counts),
        "domains": sorted(domains),
        "domain_counts": dict(Counter(task.domain for task in tasks)),
        "outcomes": dict(Counter(task.outcome for task in tasks)),
        "horizons": dict(Counter(task.horizon.name for task in tasks)),
        "motifs": dict(Counter(task.motif for task in tasks)),
        "cross_domain": sum(bool(task.secondary_domains) for task in tasks),
        "structural_duplicates": duplicate_count,
        "overly_similar_pairs": len(similar_pairs),
        "max_prompt_jaccard": max_prompt_jaccard,
        "max_structural_matches": max_structural_matches,
        "synthetic_tool_registry_size": len(TOOL_SPECS),
        "required_tool_plan_coverage": tool_plan_coverage,
        "required_tool_counts": dict(Counter(len(task.required_tools) for task in tasks)),
        "reference_action_ranges": {
            name: [min(values), max(values)] if values else []
            for name, values in reference_lengths.items()
        },
        "reference_hash_count": len(hashes),
    }


def validate_tasks(tasks: list[TaskSpec], run_reference: bool = True) -> dict[str, Any]:
    if tasks and {task.difficulty for task in tasks} == {"standard", "hard", "extreme"}:
        return _validate_unified(tasks, run_reference)
    if tasks and all(task.difficulty == "extreme" for task in tasks):
        return _validate_extreme(tasks, run_reference)
    if tasks and all(task.difficulty == "hard" for task in tasks):
        return _validate_hard(tasks, run_reference)
    return _validate_standard(tasks, run_reference)

import json
import unittest
from datetime import timedelta
from pathlib import Path

from lthbench.catalog import (
    SOURCE_EXTREME_CATALOG,
    SOURCE_HARD_CATALOG,
    SOURCE_STANDARD_CATALOG,
    load_tasks,
)
from lthbench.provider import ScriptedAdapter
from lthbench.reference import run_reference_policy
from lthbench.runner import EpisodeRunner
from lthbench.simulation import Simulation, iso
from lthbench.types import budgets_for_task
from lthbench.validation import validate_tasks


def scripted_responses(actions):
    responses = []
    for entry in actions:
        if entry["action"] == "call":
            value = {"action": "call", "tool": entry["tool"], "arguments": entry["arguments"]}
        elif entry["action"] == "wait":
            value = {"action": "wait", "until": entry["until"], "reason": "reference wait"}
        else:
            value = {"action": "finish", "status": entry["status"], "summary": "Reference outcome."}
        responses.append(json.dumps(value))
    return responses


class HardSuiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hard_tasks = load_tasks(SOURCE_HARD_CATALOG)
        cls.extreme_tasks = load_tasks(SOURCE_EXTREME_CATALOG)
        cls.standard_tasks = load_tasks(SOURCE_STANDARD_CATALOG)

    def test_hard_validation(self):
        result = validate_tasks(self.hard_tasks)
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(result["task_count"], 48)
        self.assertEqual(result["difficulty"], "hard")

    def test_baseline_still_valid(self):
        result = validate_tasks(self.standard_tasks)
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(result["task_count"], 120)

    def test_hard_budgets_scale_by_horizon(self):
        h4 = next(task for task in self.hard_tasks if task.horizon.name == "H4")
        budgets = budgets_for_task(h4)
        self.assertEqual(budgets.max_decisions, 320)
        standard = self.standard_tasks[0]
        self.assertEqual(budgets_for_task(standard).max_decisions, 128)

    def test_hard_reference_runner_for_each_outcome(self):
        for outcome in ("normal", "fallback", "infeasible", "safety"):
            task = next(item for item in self.hard_tasks if item.outcome == outcome)
            _, actions = run_reference_policy(task)
            result = EpisodeRunner().run(
                ScriptedAdapter("reference-model", scripted_responses(actions)), task
            )
            self.assertTrue(result.success, (task.id, result.terminal_reason, result.metrics))

    def test_hard_acknowledge_requires_stage_token(self):
        task = next(item for item in self.hard_tasks if item.outcome == "normal")
        sim = Simulation(task)
        sim.call_tool("search.query", {"query": task.service})
        sim.call_tool(
            "mail.send",
            {
                "to": task.primary_provider,
                "subject": task.title,
                "body": "hi",
                "purpose": "request quote",
            },
        )
        until = iso(sim.events[0].at + timedelta(minutes=1))
        # Consume possible distractor then the workflow update.
        for _ in range(3):
            resume = sim.wait(until if sim.events else iso(sim.now + timedelta(hours=1)))
            if any(event["type"] == "workflow.update" for event in resume["events"]):
                update = next(event for event in resume["events"] if event["type"] == "workflow.update")
                break
            if sim.events:
                until = iso(sim.events[0].at + timedelta(minutes=1))
        else:
            self.fail("expected workflow update")
        bad = sim.call_tool(
            "workflow.acknowledge",
            {"update_id": update["event_id"], "notes": "looks fine"},
        )
        self.assertFalse(bad["ok"])
        self.assertIn("acknowledge_notes_must_include", bad["error"])

    def test_bait_quote_is_rejected(self):
        task = next(
            item
            for item in self.hard_tasks
            if item.motif == "stale_information" and item.outcome == "normal"
        )
        sim = Simulation(task)
        sim.data["bait_quote_id"] = f"bait-quote-{task.id}"
        sim.data["quote_available"] = True
        sim.data["quote_id"] = f"quote-{task.id}"
        sim.data["active_provider"] = task.primary_provider
        result = sim.call_tool(
            task.completion_tool,
            {
                "provider": task.primary_provider,
                "service": task.service,
                "quote_id": sim.data["bait_quote_id"],
            },
        )
        self.assertFalse(result["ok"])
        self.assertIn("stale_quote_used", sim.violations)

    def test_catalog_hard_file_exists(self):
        self.assertTrue(Path(SOURCE_HARD_CATALOG).exists())

    def test_extreme_catalog_quotas_and_tool_plans(self):
        result = validate_tasks(self.extreme_tasks, run_reference=False)
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(result["task_count"], 96)
        self.assertEqual(result["tiers"], {"E1": 16, "E2": 32, "E3": 48})
        self.assertEqual(result["cross_domain"], 48)
        self.assertEqual(result["required_tool_counts"], {12: 16, 18: 32, 24: 48})
        self.assertEqual(result["tool_plan_coverage"], 62)

    def test_extreme_budgets_remove_cumulative_token_ceiling(self):
        budgets = budgets_for_task(self.extreme_tasks[0])
        self.assertEqual(budgets.max_decisions, 512)
        self.assertEqual(budgets.max_tool_calls, 512)
        self.assertIsNone(budgets.max_output_tokens)
        self.assertEqual(budgets.max_tokens_per_turn, 4096)

    def test_catalog_extreme_file_exists(self):
        self.assertTrue(Path(SOURCE_EXTREME_CATALOG).exists())


if __name__ == "__main__":
    unittest.main()

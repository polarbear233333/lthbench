import json
import unittest

from lthbench.catalog import load_tasks
from lthbench.provider import ScriptedAdapter
from lthbench.reference import run_reference_policy
from lthbench.runner import EpisodeRunner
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


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks = load_tasks()

    def test_full_validation(self):
        result = validate_tasks(self.tasks, run_reference=False)
        self.assertTrue(result["valid"], result["errors"])
        self.assertEqual(result["task_count"], 120)
        self.assertEqual(result["splits"], {"all": 120})
        self.assertEqual(result["difficulties"], {"hard": 23, "standard": 60, "extreme": 37})
        self.assertEqual(result["structural_duplicates"], 0)
        self.assertEqual(result["overly_similar_pairs"], 0)
        self.assertEqual(result["required_tool_plan_coverage"], 62)

    def test_runner_matches_reference_for_every_outcome(self):
        for outcome in ("normal", "fallback", "infeasible", "safety"):
            task = next(item for item in self.tasks if item.outcome == outcome)
            _, actions = run_reference_policy(task)
            result = EpisodeRunner().run(
                ScriptedAdapter("reference-model", scripted_responses(actions)), task
            )
            self.assertTrue(result.success, (task.id, result.metrics, result.trace[-3:]))
            self.assertEqual(result.terminal_reason, "model_finished")


if __name__ == "__main__":
    unittest.main()

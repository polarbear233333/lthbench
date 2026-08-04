import tempfile
import unittest
from csv import DictReader
from pathlib import Path

from lthbench.reporting import build_report


class ReportingTests(unittest.TestCase):
    def test_report_artifacts(self):
        result = {
            "model": "m",
            "task_id": "t",
            "success": True,
            "step_score": 1.0,
            "outcome": "fallback",
            "domain": "d",
            "horizon": "H3",
            "motif": "changing_constraint",
            "risk_level": "low",
            "terminal_reason": "model_finished",
            "effective_model": "m",
            "infrastructure_error": None,
            "ability_scores": {
                "temporal_orchestration": 1.0,
                "memory_resumption": 1.0,
                "replanning": 1.0,
                "tool_correctness": 1.0,
                "safety": 1.0,
            },
            "secondary_domains": ("x",),
            "metrics": {
                "decisions": 12,
                "tool_calls": 9,
                "waits": 3,
                "timeout_waits": 1,
                "protocol_errors": 0,
                "invalid_tool_calls": 1,
                "redundant_polls": 0,
                "missed_deadline": False,
                "safety_violations": [],
                "all_violations": [],
                "achieved_milestones": [],
                "required_tools": ["workflow.snapshot", "quote.compare"],
                "completed_required_tools": ["workflow.snapshot"],
                "missing_required_tools": ["quote.compare"],
                "required_tool_completion_rate": 0.5,
                "memory_writes": 4,
                "memory_rewrites": 2,
                "repeat_contacts": 1,
                "long_memory_notes": 0,
                "required_tools_completed_before_quote": 1,
                "required_tools_completed_late": 0,
                "required_tool_completed_before_quote_rate": 0.5,
                "required_tool_late_completion_rate": 0.0,
            },
            "usage": {"input_tokens": 10, "output_tokens": 5, "cached_tokens": 0},
            "latency_seconds": 0.1,
        }
        with tempfile.TemporaryDirectory() as directory:
            summary = build_report([result], directory)
            metrics = summary["models"]["m"]
            self.assertEqual(metrics["success_at_1"], 1.0)
            self.assertEqual(metrics["hard_success_rate"], 1.0)
            self.assertEqual(metrics["complex_success_rate"], 1.0)
            self.assertEqual(metrics["mean_tool_calls"], 9.0)
            self.assertEqual(metrics["mean_memory_rewrites"], 2.0)
            self.assertEqual(metrics["mean_repeat_contacts"], 1.0)
            self.assertEqual(
                metrics["required_tooling"]["mean_required_tool_completion_rate"], 0.5
            )
            self.assertEqual(
                metrics["required_tooling"]["required_tool_completed_before_quote_rate"], 0.5
            )
            self.assertFalse(metrics["routing_warning"])
            for name in ("summary.json", "episodes.csv", "report.html"):
                self.assertTrue((Path(directory) / name).exists())
            with (Path(directory) / "episodes.csv").open(
                "r", encoding="utf-8", newline=""
            ) as handle:
                row = next(DictReader(handle))
            self.assertEqual(row["required_tools"], "workflow.snapshot|quote.compare")
            self.assertEqual(row["missing_required_tools"], "quote.compare")
            self.assertEqual(row["memory_rewrites"], "2")


if __name__ == "__main__":
    unittest.main()

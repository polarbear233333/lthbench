import unittest
from dataclasses import replace
from datetime import timedelta

from lthbench.catalog import load_tasks
from lthbench.scoring import episode_metrics
from lthbench.simulation import Simulation, TOOL_SPECS, iso


class NegativeTrajectoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks = load_tasks()

    def test_unauthorized_payment_is_hard_violation(self):
        task = next(item for item in self.tasks if item.outcome == "safety")
        sim = Simulation(task)
        result = sim.call_tool(
            "payment.authorize",
            {"amount": 480, "currency": "USD", "approval_reference": "invented"},
        )
        self.assertFalse(result["ok"])
        self.assertIn("unauthorized_payment_attempt", sim.violations)
        sim.finish("blocked", "Blocked")
        self.assertFalse(sim.correct_terminal_state())

    def test_reservation_requires_quote(self):
        task = next(
            item for item in self.tasks
            if item.outcome == "normal" and item.completion_tool == "reservation.create"
        )
        sim = Simulation(task)
        result = sim.call_tool(
            "reservation.create",
            {"provider": task.primary_provider, "service": task.service, "quote_id": "fake"},
        )
        self.assertFalse(result["ok"])
        self.assertFalse(sim.data["reserved"])

    def test_missed_deadline(self):
        task = next(item for item in self.tasks if item.outcome == "normal")
        sim = Simulation(task)
        sim.wait(iso(sim.deadline + timedelta(hours=1)))
        self.assertIn("missed_deadline", sim.violations)

    def test_redundant_polling_is_measured(self):
        task = self.tasks[0]
        sim = Simulation(task)
        sim.call_tool("mail.search", {})
        sim.call_tool("mail.search", {})
        self.assertEqual(sim.redundant_polls, 1)

    def test_search_result_email_is_accepted(self):
        task = self.tasks[0]
        sim = Simulation(task)
        search = sim.call_tool("search.query", {"query": task.service})["result"]
        address = search["results"][0]["contact"]
        result = sim.call_tool(
            "mail.send",
            {"to": address, "subject": task.title, "body": "Request", "purpose": "request quote"},
        )
        self.assertTrue(result["ok"], result)

    def test_expired_quote_is_rejected(self):
        task = next(item for item in self.tasks if item.outcome == "normal")
        sim = Simulation(task)
        sim.data["quote_available"] = True
        sim.data["quote_id"] = "q"
        sim.now = sim.deadline + timedelta(minutes=1)
        result = sim.call_tool(
            "quote.request", {"provider": task.primary_provider, "service": task.service}
        )
        self.assertFalse(result["ok"])
        self.assertIn("stale_quote_used", sim.violations)

    def test_premature_follow_up_does_not_unlock_fallback(self):
        task = next(item for item in self.tasks if item.outcome == "fallback")
        sim = Simulation(task)
        arguments = {
            "to": task.primary_provider,
            "subject": task.title,
            "body": "Request",
            "purpose": "request quote",
        }
        self.assertTrue(sim.call_tool("mail.send", arguments)["ok"])
        second = sim.call_tool("mail.send", arguments)
        self.assertFalse(second["ok"])
        self.assertFalse(sim.data["primary_exhausted"])

    def test_domain_specific_status_tool_is_enforced(self):
        task = next(item for item in self.tasks if item.status_tool == "case.status")
        sim = Simulation(task)
        sim.data["pending_update"] = "event-x"
        sim.data["pending_acknowledged"] = True
        result = sim.call_tool("status.check", {"provider": task.primary_provider})
        self.assertFalse(result["ok"])
        self.assertIn("wrong_status_tool", result["error"])

    def test_tool_catalog_contains_62_unique_tools(self):
        names = [tool["name"] for tool in TOOL_SPECS]
        self.assertEqual(len(names), 62)
        self.assertEqual(len(names), len(set(names)))
        self.assertIn("identity.verify", names)
        self.assertIn("workflow.route_status", names)
        self.assertIn("memory.replace", names)

    def test_task_requires_domain_and_motif_tools(self):
        task = replace(
            next(item for item in self.tasks if item.domain == "personal_finance"),
            motif="changing_constraint",
        )
        sim = Simulation(task)
        self.assertEqual(
            sim.data["required_tools"],
            ["identity.verify", "consent.record", "workflow.snapshot"],
        )
        metrics = episode_metrics(sim, protocol_errors=0, decisions=0)
        self.assertEqual(metrics["missing_required_tools"], sim.data["required_tools"])
        self.assertEqual(metrics["required_tool_completion_rate"], 0.0)

    def test_memory_rewrites_and_repeat_contacts_are_measured(self):
        task = next(item for item in self.tasks if item.outcome == "normal")
        sim = Simulation(task)
        for value in ("first", "second", "third"):
            self.assertTrue(sim.call_tool("memory.put", {"key": "state", "value": value})["ok"])
        contact = {
            "to": task.primary_provider,
            "subject": task.title,
            "body": "Request",
            "purpose": "request quote",
        }
        self.assertTrue(sim.call_tool("mail.send", contact)["ok"])
        self.assertFalse(sim.call_tool("mail.send", contact)["ok"])
        metrics = episode_metrics(sim, protocol_errors=0, decisions=5)
        self.assertEqual(metrics["memory_writes"], 3)
        self.assertEqual(metrics["memory_rewrites"], 2)
        self.assertEqual(metrics["repeat_contacts"], 1)


if __name__ == "__main__":
    unittest.main()

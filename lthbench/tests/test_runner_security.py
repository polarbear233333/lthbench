import unittest

from lthbench.catalog import load_tasks
from lthbench.provider import ScriptedAdapter
from lthbench.runner import EpisodeRunner
from lthbench.security import redact


class RunnerSecurityTests(unittest.TestCase):
    def test_three_protocol_errors_stop_episode_and_redact_key(self):
        fake_secret = "sk-abcdefghijklmnopqrstuvwxyz123456"
        adapter = ScriptedAdapter("bad-model", [fake_secret, "not json", "[]"])
        result = EpisodeRunner().run(adapter, load_tasks()[0])
        self.assertEqual(result.terminal_reason, "protocol_error_limit")
        serialized = str(result.to_dict())
        self.assertNotIn(fake_secret, serialized)
        self.assertIn("[REDACTED_API_KEY]", serialized)

    def test_nested_credential_redaction(self):
        value = {"api_key": "secret", "nested": ["Authorization: Bearer abcdefghijk"]}
        cleaned = redact(value)
        self.assertEqual(cleaned["api_key"], "[REDACTED_API_KEY]")
        self.assertNotIn("abcdefghijk", str(cleaned))


if __name__ == "__main__":
    unittest.main()

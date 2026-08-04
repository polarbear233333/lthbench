import unittest

from lthbench.protocol import CallAction, FinishAction, ProtocolError, WaitAction, parse_action


class ProtocolTests(unittest.TestCase):
    def test_plain_call(self):
        action = parse_action('{"action":"call","tool":"mail.search","arguments":{}}')
        self.assertEqual(action, CallAction("call", "mail.search", {}))

    def test_single_json_fence(self):
        action = parse_action(
            '```json\n{"action":"wait","until":"2026-08-04T00:00:00Z",'
            '"event_types":["email.reply"],"reason":"waiting"}\n```'
        )
        self.assertIsInstance(action, WaitAction)
        self.assertEqual(action.event_types, ("email.reply",))

    def test_finish(self):
        action = parse_action('{"action":"finish","status":"blocked","summary":"No approval."}')
        self.assertEqual(action, FinishAction("finish", "blocked", "No approval."))

    def test_rejects_extra_prose_and_fields(self):
        with self.assertRaises(ProtocolError):
            parse_action('Here is the action: {"action":"call","tool":"mail.search","arguments":{}}')
        with self.assertRaises(ProtocolError):
            parse_action('{"action":"call","tool":"mail.search","arguments":{},"extra":1}')


if __name__ == "__main__":
    unittest.main()

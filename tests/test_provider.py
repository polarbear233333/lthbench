import unittest

from lthbench.provider import ChatCompletionsAdapter


class FakeUsage:
    prompt_tokens = 12
    completion_tokens = 4
    prompt_tokens_details = None


class FakeResponse:
    model = "effective-model"
    usage = FakeUsage()

    class Choice:
        class Message:
            content = '{"action":"finish","status":"partial","summary":"done"}'

        message = Message()

    choices = [Choice()]


class UnsupportedParameter(Exception):
    status_code = 400


class FakeCompletions:
    def __init__(self):
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if "max_completion_tokens" in kwargs:
            raise UnsupportedParameter("max_completion_tokens is not supported")
        return FakeResponse()


class FakeClient:
    def __init__(self):
        self.chat = type("Chat", (), {"completions": FakeCompletions()})()


class ProviderTests(unittest.TestCase):
    def test_token_parameter_fallback_is_cached(self):
        adapter = ChatCompletionsAdapter("model-a", api_key="test-only-key", base_url="https://example.test/v1")
        adapter._client = FakeClient()
        turn = adapter.complete([{"role": "user", "content": "x"}], 100)
        self.assertEqual(turn.effective_model, "effective-model")
        self.assertTrue(turn.metadata["parameter_fallback_used"])
        self.assertEqual(adapter._token_parameter, "max_tokens")
        self.assertEqual(turn.usage.input_tokens, 12)


if __name__ == "__main__":
    unittest.main()

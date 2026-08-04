from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from typing import Any, Protocol

from .security import redact_text
from .types import ModelTurn, ModelUsage


class InfrastructureError(RuntimeError):
    pass


class ModelAdapter(Protocol):
    model: str

    def complete(self, messages: list[dict[str, str]], max_tokens: int) -> ModelTurn: ...


@dataclass
class ChatCompletionsAdapter:
    model: str
    base_url: str | None = None
    api_key: str | None = field(default=None, repr=False)
    timeout_seconds: float = 120.0
    max_retries: int = 3
    extra_parameters: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.base_url = self.base_url or os.getenv(
            "LTHBENCH_BASE_URL", "https://az.gptplus5.com/v1"
        )
        self.api_key = self.api_key or os.getenv("LTHBENCH_API_KEY")
        if not self.api_key:
            raise InfrastructureError("LTHBENCH_API_KEY is not set")
        self._token_parameter = "max_completion_tokens"
        self._client: Any | None = None

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                from openai import OpenAI
            except ImportError as exc:
                raise InfrastructureError(
                    "The 'openai' package is required. Install the project with `pip install -e .`."
                ) from exc
            self._client = OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
                timeout=self.timeout_seconds,
            )
        return self._client

    @staticmethod
    def _usage(response: Any) -> ModelUsage:
        usage = getattr(response, "usage", None)
        if usage is None:
            return ModelUsage()
        input_tokens = int(
            getattr(usage, "prompt_tokens", getattr(usage, "input_tokens", 0)) or 0
        )
        output_tokens = int(
            getattr(usage, "completion_tokens", getattr(usage, "output_tokens", 0)) or 0
        )
        details = getattr(usage, "prompt_tokens_details", None)
        cached = int(getattr(details, "cached_tokens", 0) or 0) if details else 0
        return ModelUsage(input_tokens, output_tokens, cached)

    @staticmethod
    def _status_code(exc: Exception) -> int | None:
        status = getattr(exc, "status_code", None)
        if status is not None:
            return int(status)
        response = getattr(exc, "response", None)
        return int(getattr(response, "status_code", 0) or 0) or None

    def complete(self, messages: list[dict[str, str]], max_tokens: int) -> ModelTurn:
        client = self._get_client()
        parameter_fallback_used = False
        attempt = 0
        while True:
            attempt += 1
            kwargs: dict[str, Any] = {
                "model": self.model,
                "stream": False,
                "messages": messages,
                self._token_parameter: max_tokens,
                **self.extra_parameters,
            }
            started = time.perf_counter()
            try:
                response = client.chat.completions.create(**kwargs)
                latency = time.perf_counter() - started
                choice = response.choices[0]
                content = choice.message.content
                if not isinstance(content, str):
                    content = str(content or "")
                effective_model = str(getattr(response, "model", self.model) or self.model)
                return ModelTurn(
                    content=content,
                    usage=self._usage(response),
                    latency_seconds=latency,
                    effective_model=effective_model,
                    metadata={
                        "token_parameter": self._token_parameter,
                        "parameter_fallback_used": parameter_fallback_used,
                        "request_attempts": attempt,
                    },
                )
            except Exception as exc:  # provider SDK exception classes vary by version/gateway
                status = self._status_code(exc)
                message = redact_text(str(exc), self.api_key)
                unsupported = (
                    status == 400
                    and self._token_parameter == "max_completion_tokens"
                    and "max_completion_tokens" in message
                )
                if unsupported:
                    self._token_parameter = "max_tokens"
                    parameter_fallback_used = True
                    attempt -= 1
                    continue
                retryable = status in {408, 409, 429, 500, 502, 503, 504} or status is None
                if retryable and attempt < self.max_retries:
                    time.sleep(min(4.0, 0.5 * (2 ** (attempt - 1))))
                    continue
                raise InfrastructureError(
                    f"Chat Completions request failed after {attempt} attempt(s)"
                    f" (status={status}): {message}"
                ) from exc


@dataclass
class ScriptedAdapter:
    """Deterministic adapter for tests, examples, and reference-policy validation."""

    model: str
    responses: list[str]
    effective_model: str | None = None
    calls: int = 0

    def complete(self, messages: list[dict[str, str]], max_tokens: int) -> ModelTurn:
        if self.calls >= len(self.responses):
            raise InfrastructureError("scripted_adapter_exhausted")
        content = self.responses[self.calls]
        self.calls += 1
        return ModelTurn(
            content=content,
            usage=ModelUsage(input_tokens=10, output_tokens=max(1, len(content) // 4)),
            latency_seconds=0.001,
            effective_model=self.effective_model or self.model,
        )

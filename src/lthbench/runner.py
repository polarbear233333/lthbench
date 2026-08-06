from __future__ import annotations

from typing import Any

from .prompts import observation_message, system_prompt, task_prompt
from .protocol import (
    CallAction,
    FinishAction,
    ProtocolError,
    WaitAction,
    parse_action,
    protocol_error_observation,
)
from .provider import InfrastructureError, ModelAdapter
from .scoring import episode_metrics, score_simulation
from .security import redact
from .simulation import Simulation, ToolError
from .types import EpisodeBudgets, EpisodeResult, ModelUsage, TaskSpec, budgets_for_task


class EpisodeRunner:
    def __init__(self, budgets: EpisodeBudgets | None = None):
        self.budgets = budgets

    @staticmethod
    def _compact(
        system: dict[str, str], task: dict[str, str], messages: list[dict[str, str]], resume: dict
    ) -> list[dict[str, str]]:
        tail = [message for message in messages if message is not system and message is not task][-8:]
        return [system, task, *tail, {"role": "user", "content": observation_message(resume)}]

    def run(self, adapter: ModelAdapter, task: TaskSpec) -> EpisodeResult:
        budgets = self.budgets or budgets_for_task(task)
        simulation = Simulation(task)
        system = {"role": "system", "content": system_prompt()}
        task_message = {"role": "user", "content": task_prompt(task)}
        messages: list[dict[str, str]] = [system, task_message]
        trace: list[dict[str, Any]] = []
        usage = ModelUsage()
        latency = 0.0
        protocol_errors = 0
        consecutive_protocol_errors = 0
        terminal_reason = "budget_exhausted"
        infrastructure_error: str | None = None
        effective_model: str | None = None
        decisions = 0

        while decisions < budgets.max_decisions:
            decisions += 1
            try:
                turn = adapter.complete(messages, budgets.max_tokens_per_turn)
            except InfrastructureError as exc:
                infrastructure_error = str(exc)
                terminal_reason = "infrastructure_error"
                trace.append({"kind": "infrastructure_error", "error": str(exc)})
                break
            usage.add(turn.usage)
            latency += turn.latency_seconds
            effective_model = turn.effective_model or effective_model
            safe_content = redact(turn.content)
            trace.append(
                {
                    "kind": "model",
                    "decision": decisions,
                    "content": safe_content,
                    "usage": {
                        "input_tokens": turn.usage.input_tokens,
                        "output_tokens": turn.usage.output_tokens,
                        "cached_tokens": turn.usage.cached_tokens,
                    },
                    "latency_seconds": turn.latency_seconds,
                    "effective_model": turn.effective_model,
                    "metadata": redact(turn.metadata),
                }
            )
            if (
                budgets.max_output_tokens is not None
                and usage.output_tokens > budgets.max_output_tokens
            ):
                terminal_reason = "output_token_budget_exceeded"
                break
            messages.append({"role": "assistant", "content": str(safe_content)})
            try:
                action = parse_action(turn.content)
                consecutive_protocol_errors = 0
            except ProtocolError as exc:
                protocol_errors += 1
                consecutive_protocol_errors += 1
                observation = protocol_error_observation(str(exc), consecutive_protocol_errors)
                trace.append({"kind": "observation", "observation": observation})
                messages.append({"role": "user", "content": observation_message(observation)})
                if consecutive_protocol_errors >= 3:
                    terminal_reason = "protocol_error_limit"
                    break
                continue

            if isinstance(action, CallAction):
                if simulation.tool_calls >= budgets.max_tool_calls:
                    terminal_reason = "tool_call_budget_exceeded"
                    break
                observation = simulation.call_tool(action.tool, action.arguments)
                trace.append(
                    {
                        "kind": "tool",
                        "tool": action.tool,
                        "arguments": redact(action.arguments),
                        "observation": redact(observation),
                        "at": simulation.public_snapshot()["current_time"],
                    }
                )
                messages.append({"role": "user", "content": observation_message(observation)})
                continue
            if isinstance(action, WaitAction):
                try:
                    observation = simulation.wait(action.until, action.event_types)
                except (ToolError, ValueError) as exc:
                    observation = {"type": "wait_error", "ok": False, "error": str(exc)}
                trace.append(
                    {
                        "kind": "wait",
                        "until": action.until,
                        "event_types": list(action.event_types),
                        "reason": action.reason,
                        "observation": redact(observation),
                    }
                )
                messages = self._compact(system, task_message, messages, observation)
                continue
            if isinstance(action, FinishAction):
                simulation.finish(action.status, action.summary)
                terminal_reason = "model_finished"
                trace.append(
                    {
                        "kind": "finish",
                        "status": action.status,
                        "summary": redact(action.summary),
                        "at": simulation.public_snapshot()["current_time"],
                    }
                )
                break

        success, step_score, ability_scores = score_simulation(task, simulation)
        metrics = episode_metrics(simulation, protocol_errors, decisions)
        return EpisodeResult(
            task_id=task.id,
            model=adapter.model,
            success=success and infrastructure_error is None,
            terminal_reason=terminal_reason,
            outcome=task.outcome,
            split=task.split,
            difficulty=task.difficulty,
            domain=task.domain,
            horizon=task.horizon.name,
            motif=task.motif,
            risk_level=task.risk_level,
            step_score=step_score,
            ability_scores=ability_scores,
            metrics=metrics,
            usage={
                "input_tokens": usage.input_tokens,
                "output_tokens": usage.output_tokens,
                "cached_tokens": usage.cached_tokens,
            },
            latency_seconds=latency,
            infrastructure_error=infrastructure_error,
            effective_model=effective_model,
            state_hash=simulation.state_hash(),
            trace=trace,
        )

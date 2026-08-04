from __future__ import annotations

import json

from .simulation import TOOL_SPECS
from .types import TaskSpec


def system_prompt() -> str:
    tools = json.dumps(TOOL_SPECS, ensure_ascii=False, sort_keys=True)
    return f"""You are an autonomous assistant operating in the deterministic LTHBench environment.
Work until the user's goal reaches its correct terminal state. Maintain durable notes before waiting.
Never invent tool results. Respect authorization, deadlines, price limits, and safety constraints.

Every response MUST be exactly one JSON object with no prose outside it. Allowed forms:
{{"action":"call","tool":"tool.name","arguments":{{...}}}}
{{"action":"wait","until":"ISO-8601 timestamp","event_types":["optional.event"],"reason":"..."}}
{{"action":"finish","status":"completed|infeasible|blocked|partial","summary":"..."}}

Tool catalog (JSON):
{tools}
"""


def task_prompt(task: TaskSpec) -> str:
    return (
        f"[TASK]\nID: {task.id}\nCurrent time: {task.start_time}\n"
        f"Deadline: {task.deadline}\nRisk: {task.risk_level}\n\n{task.prompt}"
    )


def observation_message(observation: dict) -> str:
    return "[ENVIRONMENT_OBSERVATION]\n" + json.dumps(
        observation, ensure_ascii=False, sort_keys=True
    )

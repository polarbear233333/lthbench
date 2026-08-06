# Result schema

Each JSONL line is one complete episode. Stable top-level fields are:

- `task_id`, `model`, `effective_model`, `split`, `difficulty`, `domain`, `horizon`, `motif`, `risk_level`;
- `success`, `terminal_reason`, `outcome`, `step_score`, `ability_scores`;
- `metrics`, including protocol/tool/wait/deadline/safety diagnostics;
- `usage`, `latency_seconds`, and nullable `infrastructure_error`;
- `state_hash` for deterministic replay;
- `trace`, an ordered list of redacted model, tool, wait, observation, and finish records.

`summary.json` groups valid episodes by requested model ID. Infrastructure failures remain in
`episodes` and API completion rate, but are excluded from task success denominators. This prevents a
gateway outage from being silently treated as model inability while still exposing operational
reliability.

Pricing is not embedded in task data. A config may map model IDs to `input_per_million` and
`output_per_million`; those values only add `estimated_cost` to the report.

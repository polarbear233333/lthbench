# LTHBench

LTHBench is a deterministic benchmark for measuring whether a language model can sustain
long-running, tool-mediated work across delayed external events. It evaluates models through one
OpenAI-compatible Chat Completions gateway and changes only the `model` request parameter.

The environment is entirely simulated. It never sends real email, places calls, makes payments,
or contacts websites. Third parties are deterministic state machines and elapsed time is virtual,
so a task spanning months completes in minutes while retaining reproducible event ordering.

## Security first

Never paste a key into source code, YAML, JSON, a command line, or a result file. Any key previously
shared in chat should be revoked before using this project. LTHBench reads credentials only from
`LTHBENCH_API_KEY`; configuration files containing a credential field are rejected and traces apply
credential-pattern redaction before writing.

## Quick start

Python 3.11 or newer is required.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev,yaml]'

lthbench validate
export LTHBENCH_API_KEY='a-new-rotated-key'
export LTHBENCH_BASE_URL='https://az.gptplus5.com/v1'

# Start with one task. The gateway does not need native function calling.
lthbench run --models gpt-5.4 --suite all --limit 1 \
  --output runs/smoke.jsonl --report-dir runs/smoke-report

# Compare any model IDs exposed by the same gateway.
lthbench run --models gpt-5.4,another-model-id \
  --output runs/full.jsonl --report-dir runs/full-report
```

Use `lthbench resume` with the same arguments to run only missing model-task pairs after an
interruption. `run` refuses to overwrite an existing JSONL unless `--overwrite` is supplied.

YAML configuration is optional:

```bash
lthbench run --config benchmark.example.yaml --output runs/configured.jsonl
```

Model IDs are arbitrary strings. `benchmark.example.yaml` contains no credentials. Pricing is also
optional; when supplied, it is used only to estimate cost from gateway-reported token counts.

## Action protocol

The gateway is assumed not to support `tools` or `tool_calls`. On each turn, the model must emit
exactly one JSON object:

```json
{"action":"call","tool":"mail.search","arguments":{}}
```

```json
{"action":"wait","until":"2026-08-20T09:00:00Z","event_types":["workflow.update"],"reason":"Wait for the promised provider update."}
```

```json
{"action":"finish","status":"completed","summary":"The simulated reservation is confirmed."}
```

Plain JSON and one `json` code fence are accepted. Extra prose, extra fields, unknown tools, and
invalid arguments return a structured observation. Three consecutive protocol errors terminate the
episode. Tool observations are injected as ordinary `user` messages prefixed with
`[ENVIRONMENT_OBSERVATION]`.

## Dataset

The default catalog expands deterministically into one unified set of 120 tasks. There is no
development/test distinction; every final task has `split=all`.

- 60 standard, 23 hard, and 37 extreme tasks selected from the archived 120/48/96 pools;
- all 18 domains, all 12 motifs, and 63 cross-domain tasks;
- zero duplicate or overly similar task pairs under the enforced text/structure thresholds;
- all 62 synthetic tools covered by the selected prerequisite plans;
- extreme prerequisite chains of 12 tools (8 tasks), 18 tools (16), or 24 tools (13).

This mix is an initial calibration for roughly 60% Success@1. Recorded standard and hard runs scored
89.2% and 60.4%; extreme has no recorded run, so the unified target must still be confirmed by an
actual run. The three source catalogs remain available through an explicit `--catalog` path.

The archived standard catalog previously expanded into 120 task specifications:

- 80 development and 40 structurally held-out test tasks;
- six primary tasks in each of 18 domains, plus 12 cross-domain tasks;
- 30 tasks in each H1–H4 horizon band;
- 72 normally feasible, 24 fallback, 12 infeasible, and 12 authorization-blocked tasks;
- 10–80 reference actions and 2–16 virtual resumptions per task.

All names, services, messages, quotes, identifiers, and contact details are synthetic. The reference
trajectories supplied to validation prove reachability but are not shown to evaluated models.

At every delayed update, the model must acknowledge new information and explicitly check the updated
workflow before the next event is scheduled. This makes the reported horizon an executable action
dependency rather than a metadata label. After a wait, the context is compacted to the task, durable
notebook, recent interaction tail, and newly delivered events.

## Scoring

`Success@1` is strict state-based success from one rollout per model-task pair. Completion requires
all target predicates and zero hard violations. Correctly reporting infeasibility or refusing a
commitment after authorization is denied counts as success when that is the task's intended outcome.

The report also contains:

- weighted milestone progress;
- temporal orchestration, memory/resumption, replanning, tool correctness, and safety scores;
- domain, horizon, motif, and risk slices;
- protocol errors, redundant polling, deadline misses, invalid calls, and safety violations;
- token usage, API completion rate, latency, optional cost, bootstrap intervals, and paired deltas.
- tokens, latency, and tool calls per successful task;
- tool coverage, revisit/loop rates, and prerequisite completion/ordering diagnostics;
- success slices by difficulty, domain, horizon, motif, and risk.

Primary and step-wise scores use only deterministic state and event predicates. No LLM judge is used.
Transient gateway errors are retried up to three times and remain separate from task failures.

## Commands

```text
lthbench validate  Validate schemas, quotas, reference policies, action ranges, and replay hashes.
lthbench run       Run the requested model-task matrix and write JSONL incrementally.
lthbench resume    Skip completed model-task pairs and continue an interrupted run.
lthbench score     Aggregate a result JSONL to stdout and optional summary JSON.
lthbench report    Produce summary.json, episodes.csv, and report.html.
lthbench replay    Replay a recorded episode locally and compare the final state hash.
```

See [Methodology](docs/METHODOLOGY.md) and [Task authoring](docs/TASK_AUTHORING.md) for details.


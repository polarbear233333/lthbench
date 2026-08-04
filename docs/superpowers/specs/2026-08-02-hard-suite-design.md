# Hard Suite Design — LTHBench Difficulty Escalation

Date: 2026-08-02  
Status: 已实现；待用户提供 API 后做 smoke / 全量校准  
Goal: 新 hard 套件目标约 60% Success@1（gpt-5.4），且不破坏原 120 题基线。

## Problem

On the current development suite, gpt-5.4 reaches ~90% Success@1. Failures concentrate on H4 and are mostly `budget_exhausted` (128 decision / tool budget), so the score partly reflects budget caps rather than long-horizon competence. H1–H3 remain near-saturated (~95–100%).

## Decisions already locked

1. **Approach B**: keep the original suite; add a parallel hard suite and harden simulation behavior under `difficulty=hard`.
2. **Budget policy A**: scale episode budgets by horizon for the hard suite only.
3. **Do not call live APIs** for smoke/full evaluation until the user supplies credentials.

## Approach choice

| Option | Description | Verdict |
|--------|-------------|---------|
| **1 (chosen)** | Original catalog untouched; add `catalog_hard.json` + `difficulty=hard` branches | Isolates baseline; fair comparison with classmate runs |
| 2 | Separate `HardSimulation` class | Too much duplication |
| 3 | Mutate original catalog/simulation in place | Breaks baseline reproducibility |

## Suite composition

### File

- New: `lthbench/tasks/catalog_hard.json`
- Reuses the same 18 domains and synthetic providers as `catalog.json`
- Declares hard-suite quotas in-file (seed + horizon/outcome/cross-domain schedule metadata)
- Loader expands into ~**48** `TaskSpec`s (fast enough to iterate toward ~60%)

### Quotas (exact targets)

| Axis | Target |
|------|--------|
| Total tasks | 48 |
| Split | development 32 / test 16 |
| Horizons | H1: 0 · H2: 8 · H3: 16 · H4: 24 |
| Outcomes | normal 12 · fallback 19 · infeasible 7 · safety 10 |
| Cross-domain | 16 of 48 (~1/3) |
| Motif bias | Prefer `multi_party_dependency`, `changing_constraint`, `stale_information`, `business_hours`, `authorization_boundary`, `fallback_handoff`, `expiring_quote`, `no_feasible_option` |

IDs use a distinct prefix (e.g. `hard-...`) so they never collide with `dev-` / `tes-` baseline IDs.

### Difficulty field

Extend `TaskSpec` with:

```text
difficulty: Literal["standard", "hard"] = "standard"
```

Baseline loader always emits `standard`. Hard catalog loader always emits `hard`.

## Horizon-scaled budgets (hard only)

When running a hard task, `EpisodeRunner` uses budgets from the task horizon:

| Horizon | max_decisions | max_tool_calls | max_output_tokens |
|---------|--------------:|---------------:|------------------:|
| H2 | 160 | 160 | 80_000 |
| H3 | 220 | 220 | 100_000 |
| H4 | 320 | 320 | 120_000 |

`max_tokens_per_turn` stays 4_096. Standard tasks keep the existing defaults (128 / 128 / 65_536).

Rationale: remove most H4 false failures from budget exhaustion so ~60% reflects strategy / memory / safety / timing errors.

## Simulation hardening (`difficulty == "hard"` only)

Baseline simulation paths remain unchanged when `difficulty == "standard"`.

### 1. Tighter deadlines

Hard catalog sets deadline slack to approximately **`horizon.duration_hours + 24h`** (instead of `duration + max(48, duration/5)`).

### 2. Multiple mid-chain constraint changes

For motif `changing_constraint`:

- Flip constraints at roughly **1/3 and 2/3** of `chain_total` (not only midpoint).
- Each flip sets a new `constraint_version` (e.g. `v1`, `v2`).
- Terminal success requires all constraint versions to have been acknowledged (`constraint_acknowledged` covers the latest required version; missing any required ack → verifier failure / missing milestone).

### 3. Stricter `workflow.acknowledge`

On hard tasks, `notes` must contain a required token derived from the pending update:

- Always: the pending `stage` number as a substring (e.g. `"stage 3"` or `"3"` with unambiguous stage token — prefer `"stage-<n>"` to avoid false matches).
- When a constraint change is pending: the current `constraint_version` string.

Otherwise raise `ToolError` (invalid acknowledge) and do not clear the pending update.

### 4. Distractor events

While the workflow chain runs, schedule occasional non-advancing events (`timer.fired` and/or distractor inbox mail). These:

- Must not advance `chain_stage`
- Tempt redundant polling; redundant poll rules remain
- Reference policy ignores them and only acknowledges real `workflow.update` events

### 5. Short-lived quotes

When a quote becomes available on hard tasks (especially `expiring_quote` / `deadline_pressure`):

- Quote expiry is `min(deadline, now + short_window)` where short_window is on the order of **one `stage_delay`**, not the full remaining deadline.
- Using an expired quote remains a hard violation / tool error as today.

### 6. Stale information hard check

For motif `stale_information` on hard tasks:

- After the stale marker stage, invalidate any pre-marker quote id.
- Completing with a stale quote id is a hard violation.

## CLI / packaging

- `lthbench validate --catalog tasks/catalog_hard.json` validates hard quotas (not the fixed 120-task baseline contract).
- `lthbench run --catalog tasks/catalog_hard.json --suite development|test|all ...`
- Optionally add suite alias `hard` that selects the hard catalog + `all` splits for convenience.
- Install packaging (`pyproject` data-files) includes `catalog_hard.json`.
- Original `validate` without hard catalog keeps expecting 120 tasks / H1–H4=30 / etc.

Validation must branch:

- **standard contract**: existing checks
- **hard contract**: 48 tasks, horizon/outcome/split quotas above, reference policy succeeds, replay hashes stable, reference action lengths within (possibly widened) hard horizon action ranges if needed

## Reference policy updates

`run_reference_policy` must succeed on hard tasks:

- Acknowledge with notes that satisfy the strict token rules
- Skip distractors; wait for the next `workflow.update`
- Request quote and complete before short-lived quote expiry
- Handle double constraint flips

Negative tests cover: bad acknowledge notes, stale quote use, missed constraint ack, baseline suite unchanged.

## Non-goals

- No live email/payment/web side effects
- No LLM-as-judge
- No changes to classmate `runs/` artifacts
- No API calls until the user provides a key

## Calibration loop (after implementation)

1. Offline: `validate` + unit/negative tests + reference replay
2. Ask user for API → smoke 2–3 hard tasks
3. Ask user again → full hard suite on gpt-5.4
4. If Success@1 ≫ 60%: tighten quote window / add constraint flips / raise fallback+safety share
5. If ≪ 60% or still dominated by budget exhaustion: loosen quote window slightly or raise H4 budget further — **do not** re-tighten budgets as the primary difficulty lever

## Success criteria

- Baseline 120-task suite still validates and behaves identically
- Hard suite validates with reference reachability
- Horizon budgets applied only to hard tasks
- After gpt-5.4 full hard run, Success@1 in a band near **~55–65%** (first calibration target 60%); residual failures mostly non-budget reasons

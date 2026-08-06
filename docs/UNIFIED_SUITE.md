# Unified 120-task suite

The default `tasks/catalog_final.json` composes the three archived source pools into a single
deterministic suite. All final tasks use `split=all`; development and test are no longer selectable
from the normal CLI workflow.

Final task IDs are intentionally opaque and sequential (`final-001` through `final-120`). Source
development/test labels are not embedded in the public ID; use the `difficulty`, domain, horizon,
and motif fields for analysis.

## Selection and calibration

The composition is 60 standard, 23 hard, and 37 extreme tasks. A deterministic greedy selector
prioritizes underrepresented domains, secondary-domain pairings, outcomes, motifs, horizons, risk
levels, and required-tool plans. It rejects a pair when normalized prompt-token Jaccard is at least
0.99 or when at least 7 of 8 core structural dimensions match. Validation recomputes every pair and
fails if either threshold is crossed. In the selected suite, the observed maxima are 0.9678 and 6/8.

The roughly 60% target is a calibration hypothesis, not a measured final score. The recorded source
runs give 89.2% for standard (107/120 across the old splits) and 60.4% for hard (29/48). There is no
extreme run in `runs/`. If the selected extreme subset scores about 20%, the weighted estimate is
in the low-60% range. Run the unified suite before publishing a calibrated success rate, then adjust only the
versioned composition if the result is outside the intended band.

## Synthetic tools

The simulator registry contains 62 unique tools. Every episode still uses the core workflow tools.
In addition, the selected extreme tasks impose ordered prerequisite plans: 8 tasks require 12 tools,
16 require 18, and 13 require 24. Together those plans cover all 62 registry tools. The other 83 tasks
have no extra extreme prerequisite plan; this does not mean they are tool-free.

## Metrics

Success@1 is the primary strict terminal-state metric, but it is not the only metric. Reports include
weighted step score; five ability scores; success slices by difficulty, domain, horizon, motif and
risk; fallback, safe-failure, stale-information, hard and complex-task rates; 95% task-bootstrap
intervals and paired model deltas; API completion and routing diagnostics; violations, deadline
misses, protocol errors, invalid calls and redundant polling; memory and repeat-contact behavior;
and detailed tool coverage, revisit, loop, prerequisite completion and prerequisite ordering rates.

Efficiency is measured by total input/output tokens and latency, mean decisions/tool calls/waits,
tokens per success, latency per success, tool calls per success, and optional estimated monetary cost.

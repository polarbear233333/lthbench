# Task authoring

The public `tasks/catalog.json` is the source distribution. `lthbench.catalog.load_tasks()` expands it
into immutable `TaskSpec` objects with deterministic IDs, splits, horizons, outcomes, timestamps,
prompts, and milestone verifiers.

## Catalog rules

- Domain identifiers must match the 18 top-level taxonomy entries.
- Every domain supplies a service, primary provider, and fallback provider using synthetic names.
- Cross-domain pairs add a secondary dependency without changing the primary-domain quota.
- The fixed seed shuffles outcome and horizon schedules while preserving exact global quotas.
- No task may contain live contact information, credentials, private data, or a real transactional
  target.
- A primary domain selects one of three state tools and one of three completion tools, so domain
  coverage changes the executable action space rather than only renaming the prompt.

## Adding a domain or scenario

1. Update `tasks/catalog.json` and its schema.
2. Add or adjust the deterministic prompt template in `lthbench.catalog`.
3. Define any new state transition in `Simulation`; tools must remain side-effect-free.
4. Express success through state predicates and milestones rather than a single gold trajectory.
5. Extend the reference policy and at least one negative mutation test.
6. Run `lthbench validate` and the full test suite.

Validation fails if suite size, splits, horizons, outcomes, domains, action lengths, reachability, or
deterministic replay differ from the declared benchmark contract.

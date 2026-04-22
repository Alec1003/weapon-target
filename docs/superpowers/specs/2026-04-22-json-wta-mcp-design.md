# JSON-Driven WTA MCP Design

- Date: 2026-04-22
- Topic: JSON input support for variable-size Weapon-Target Assignment in MCP service
- Status: Approved by user in chat before implementation

## 1. Goal and Scope

This design upgrades the MCP service to solve weapon-target assignment from JSON inputs where weapon type count (m), target count (n), and kill probability matrix dimensions are all dynamic.

In scope:
- JSON input schema for variable-size WTA
- GA representation update to m x n integer assignment matrix
- Objective/evaluation model and constraints validation
- MCP response format with allocation, metrics, and validation status
- Unit tests for schema and constraint correctness

Out of scope:
- MILP/OR-tools exact optimization integration
- multi-stage campaign planning beyond single assignment run
- breaking removal of existing file-based workflows in this iteration

## 2. Problem Model

### 2.1 Inputs

Required:
- `weapon_counts: List[int]` (length m)
- `target_values: List[float]` (length n)
- `kill_prob: List[List[float]]` with exact shape m x n

Optional constraints:
- `max_weapons_per_target: int`
- `weapon_costs: List[float]` (length m)
- `cost_limit: float`

### 2.2 Decision Variable

- `x[i][j]` = number of weapons of type `i` assigned to target `j`
- integer, `x[i][j] >= 0`

### 2.3 Damage Model (confirmed)

For target `j`, independent-hit model:

`P_j = 1 - product_i ((1 - p_ij) ^ x_ij)`

where `p_ij = kill_prob[i][j]`, `x_ij = x[i][j]`.

### 2.4 Objective

Maximize expected mission value:

`total_expected_value = sum_j (target_values[j] * P_j)`

## 3. Constraints and Handling

Hard constraints:
- inventory: `sum_j x[i][j] <= weapon_counts[i]`
- per-target cap (if configured): `sum_i x[i][j] <= max_weapons_per_target`
- cost cap (if configured): `sum_i sum_j x[i][j] * weapon_costs[i] <= cost_limit`

Constraint strategy:
- Use repair + penalty hybrid.
- Repair obvious overflow first (especially inventory violations).
- Apply penalty to remaining violations in fitness evaluation.

Reasoning:
- Pure penalty is unstable under high mutation.
- Pure repair can bias search too strongly.
- Hybrid keeps feasibility while preserving exploration.

## 4. API Design

## 4.1 MCP `run_experiment` request

`run_experiment(problem: dict, ga: dict | None = None, write_results: bool = True)`

`problem` fields:
- `weapon_counts`
- `target_values`
- `kill_prob`
- `max_weapons_per_target` (optional)
- `weapon_costs` (optional)
- `cost_limit` (optional)

`ga` fields with defaults (matching current behavior as much as possible):
- `population_size` (required)
- `max_iterations` (required)
- `tournament_size=0.05`
- `selection_probability=0.5`
- `selection_size=0.2`
- `mutation_probability=0.5`
- `mutation_method="swap"`
- `seed=0`

## 4.2 MCP response

- `assignment: List[List[int]]` (m x n)
- `target_kill_probs: List[float]`
- `total_expected_value: float`
- `constraints_satisfied: bool`
- `constraint_violations: List[str]`
- `solve_time_sec: float`
- `best_fitness: float`
- `iterations: int`
- `population_size: int`
- `seed: int`
- `result_file: str` (if `write_results=True`)

## 5. Core Code Changes

## 5.1 `wta_core.py`

- Add a problem schema class for JSON-driven instance.
- Add schema validation:
  - non-empty arrays
  - exact dimensions m x n
  - value ranges (`0 <= p_ij <= 1`)
  - optional constraints coherence (`weapon_costs` with `cost_limit`)
- Change individual representation from 1D assignment list to 2D matrix.
- Add evaluation functions:
  - per-target kill probability
  - total expected value
  - constraints check + violations list
  - penalized fitness score
- Preserve result writing capability.

## 5.2 `mcp_server.py`

- Replace current file-based `run_experiment(...)` signature with JSON-driven input.
- Keep `list_instances` and `summarize_instance` temporarily for backward compatibility (non-breaking for existing tooling).

## 5.3 `main.py` (non-breaking local CLI)

- Add optional JSON path input (`--input-json`) for local debugging.
- Keep old CLI args in this phase where feasible.

## 6. Testing Strategy

Add/extend unit tests to cover:
- invalid shape rejection (kill_prob dimensions mismatch)
- inventory constraint validity
- per-target cap validity
- cost limit validity
- sample 2x3 payload returns complete output structure and numeric ranges

Regression checks:
- Existing tests still pass or are updated to the new structure with clear rationale.

## 7. Compatibility and Migration

Phase 1 (this change):
- MCP solver accepts JSON dynamic problem input.
- Keep legacy utilities available to avoid abrupt breakage.

Phase 2 (later):
- deprecate instance-file path based solver entry after consumers migrate.

## 8. Risks and Mitigations

- Risk: larger search space with integer matrix may slow convergence.
  - Mitigation: seedable runs, repair strategy, parameterized population/iterations.
- Risk: malformed JSON from clients.
  - Mitigation: strict validation and actionable error messages.
- Risk: poor feasibility under strict constraints.
  - Mitigation: repair-first generation and violation diagnostics in response.

## 9. Success Criteria

- Supports variable m/n and arbitrary valid m x n probability matrix.
- Returns assignment matrix and evaluation metrics in one response.
- Exposes clear constraint satisfaction status.
- Reproducible with seed.
- Unit tests cover schema and constraint edge cases.

## 10. Spec Self-Review

Placeholder scan:
- No `TBD`/`TODO` placeholders remain.

Internal consistency:
- Input schema, objective, constraints, and response fields are aligned.

Scope check:
- Single implementation cycle is feasible; no forced decomposition required.

Ambiguity check:
- Damage model formula is explicit and already confirmed by user.
- Constraint semantics are explicit and machine-checkable.

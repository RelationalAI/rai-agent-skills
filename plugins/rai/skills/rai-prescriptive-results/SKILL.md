---
name: rai-prescriptive-results
description: Runs optimization solves and interprets the output — solve execution and parameters, diagnostics requests (sensitivity, conflict / IIS), status codes, solution extraction, quality assessment, sensitivity analysis, infeasibility diagnosis, and stakeholder explanation. Use when executing a formulated problem or analyzing anything a solve produced — status, duals, marginals, conflicts, trivial solutions, what-if scenarios. Formulation changes and solver selection go back to rai-prescriptive-problem.
---

# Prescriptive Results
<!-- v1-SENSITIVE -->

## Summary

**What:** The solve and everything it produces — execution and parameters, status interpretation, solution extraction, quality assessment, sensitivity analysis, infeasibility diagnosis, and result explanation.

**When to use:**
- Executing a formulated problem: `solve()` parameters, time limits, gap tolerances, diagnostics requests, parametric sweeps
- Extracting solution values; communicating any status (OPTIMAL, INFEASIBLE, DUAL_INFEASIBLE, TIME_LIMIT) to stakeholders
- Diagnosing why a solved-OPTIMAL result is trivial or wrong (all zeros, all at bounds, concentrated on one entity), or why a model is infeasible (conflict / IIS)
- Reading duals and marginals; running sensitivity / what-if analysis; explaining results in business language
- Reading a deployed model's solver results after a refresh (see Deploy-mode results)

**When NOT to use:**
- Designing or fixing the formulation (adding constraints, changing variables), classifying the problem type, or selecting a solver — see `rai-prescriptive-problem`. In particular, an OPTIMAL result the user rejects on preference grounds ("too much X") signals latent constraints, not a bug — route to `rai-prescriptive-problem` > Step 7 / constraint elicitation.
- PyRel and query syntax — see `rai-pyrel`

---

## Solve Execution

```python
problem.solve(solver_name, time_limit_sec=60)      # returns None — never assign it
model.require(problem.termination_status() == "OPTIMAL")   # engine-side check; silent without require_mode: report
si = problem.solve_info()                           # Python-side summary
si.display()
if si.termination_status != "OPTIMAL":
    print(si.error)                                 # solver-level error details
```

`problem.solve()` **returns `None`** — `result = problem.solve(...); result.status` raises `AttributeError`. Status lives in `problem.solve_info()` (Python-side) or `problem.termination_status()` — with parens — inside `model.require()` (engine-side). Check `si.solver_version` rather than hardcoding solver versions.

**Run to completion before reporting.** `solve()` blocks until the solver returns. Read terminal status + objective + variable values **in the same run** before composing any answer. A formulation summary, a "solver is still running" status, or a backgrounded solve whose output was never collected is **not a result**. If a solve is slow, raise `time_limit_sec` deliberately and wait.

### First-class solve parameters

Solver-independent names, mapped to each backend's own option (solver-specific kwargs and warm starting via `start=`: [solver-parameters.md](references/solver-parameters.md)). A backend without the option ends `OTHER_ERROR` instead of ignoring it: MiniZinc and Ipopt have no gap tolerance, Ipopt has no `solution_limit`, and MiniZinc has no `silent`. The two diagnostic flags are the caveat: any solver accepts the *request*, but output depends on model class and capability (unsupported cases degrade to empty results, a warning, or `NOT_SUPPORTED` — not a call-time error):

| Parameter | Type | Description |
|-----------|------|-------------|
| `time_limit_sec` | float | Max solve seconds (unset → solver-service default, currently 300s) |
| `silent` / `log_to_console` | bool | Suppress / stream solver output |
| `solution_limit` | int | Max points returned. MiniZinc enumerates up to K distinct solutions; HiGHS returns one, and the limit can stop its MIP search early. [solver-parameters.md](references/solver-parameters.md) > `solution_limit` semantics |
| `relative_gap_tolerance` / `absolute_gap_tolerance` | float | Optimality gap (e.g. 0.01 = 1%) |
| `print_only` / `print_format` | bool / str | `print_format` also returns the solver model as text, with or without the solve; `print_only=True` skips the solve. Formats `"moi"`, `"latex"`, `"mof"`, `"lp"`, `"mps"`, `"nl"` → `problem.read_printed_model()` or `problem.write_printed_model(path)` |
| `sensitivity` | bool | Populate post-solve duals (`reduced_cost`, `shadow_price`, `basis_status`). LP/QP only; **requires an objective**; not with `solution_limit`/`print_only` |
| `conflict` | bool | Populate conflict / IIS on an infeasible model (`con.in_conflict`, `var.*_in_conflict`, `si.conflict_status`). **No objective required**; works on MIP; not with `print_only` |

**Diagnostics are solve options, not post-processing:** request the flag on the solve whose results you read. An objectiveless `solve(sensitivity=True)` raises `ValueError` (duals are marginals of the objective); use `conflict=True` for pure-feasibility models. A MIP under `sensitivity=True` returns empty duals with a warning; Ipopt populates marginals but no `basis_status`. To add a diagnostic after a plain solve, re-solve (below).

**Unsupported operators** (not lowered to any solver when applied to a decision variable inside `solve_for`/`satisfy`/`minimize`/`maximize`): `%`, `//`, `math.floor/ceil/round/sign/clip/factorial/erf`, trig. No `if_then_else` — use `implies()` (Gurobi, MiniZinc, or HiGHS on bounded variables) or a hand-written Big-M. Full compatibility table: `rai-prescriptive-problem/references/numerical-and-mip.md`.

### Re-solving the same Problem

The same `Problem` can be solved again, and `solve_for` / `satisfy` calls accumulate (there is no removal API). A `solve()` that returns replaces every result family whatever its termination status, so a family it didn't request (`sensitivity=` / `conflict=`) comes back empty; one that raises leaves the previous results, and `solve_info()` still describes the last solve that returned. Plain and diagnostic solves follow one another in any order: re-solve an INFEASIBLE plain solve with `conflict=True`, or an OPTIMAL one with `sensitivity=True`, without rebuilding. A deployed Problem cannot switch: each refresh repeats its `configure()` request, and changing it takes a redeploy.

**Parametric sweeps and what-if re-solves.** A different constraint set needs a **fresh Problem per scenario / sweep point**; extract each point's results before moving on (a later failure can't erase earlier rows). Before re-solving a point, check whether the active constraint set actually changed — identical registrations mean a reusable result. Derive per-point inputs once, up front, not inside the loop. Loop and Scenario Concept patterns: `rai-prescriptive-problem/references/scenario-analysis.md`.

---

## Interpretation Workflow

**Precondition — a finished solve** (see Solve Execution above). Then, in order:

1. **Recall the goal** — what decisions, what objective, what constraints. OPTIMAL means nothing if the solution doesn't address the intent.
2. **Check status** (Status Interpretation) — INFEASIBLE / DUAL_INFEASIBLE / error, or TIME_LIMIT without a solution: stop, diagnose, do not present results. TIME_LIMIT with gap > 10%: flag uncertainty.
3. **Assess quality** (Quality Assessment) — trivial (all zeros, all at bounds)? Diagnose before presenting.
4. **Extract and filter** — drop near-zero noise (< 0.5 binary, < 1e-6 continuous), group by decision concept, map to business entities.
5. **Explain** (Result Explanation) — context → decisions → drivers → quality → impact → next steps.
6. **Explore what-if** (Sensitivity Analysis) — marginals rank what to perturb; scenarios quantify.

---

## Solution Extraction

**Engine-side (Relationships):** `problem.termination_status()`, `problem.objective_value()`, `problem.num_points()`, `problem.error()`, plus model-shape accessors — usable in `model.require()`/`model.select()`. Full accessor table: [solution-extraction-details.md](references/solution-extraction-details.md).

**Python-side (`solve_info()`):**

| Attribute | Type | Description |
|-----------|------|-------------|
| `si.termination_status` | `str` | `"OPTIMAL"`, `"INFEASIBLE"`, `"DUAL_INFEASIBLE"`, `"TIME_LIMIT"`, `"LOCALLY_SOLVED"`, `"SOLUTION_LIMIT"`, `"OTHER_ERROR"` |
| `si.objective_value` | float/int | Objective value — `None` when no point was returned, but an infeasible point still carries a value; **check status first** |
| `si.solve_time_sec` / `si.num_points` / `si.solver_version` | | Wall-clock, result count (an `INFEASIBLE` solve can report 1), solver version |
| `si.primal_status` | str/None | Result status of the returned point; `"FEASIBLE_POINT"` = a usable solution, `None` or `"NO_SOLUTION"` = no point. |
| `si.sensitivity` / `si.conflict` | bool | Which diagnostics this solve requested |
| `si.conflict_status` | str/None | `"CONFLICT_FOUND"` / `"NO_CONFLICT_EXISTS"` / `"NOT_SUPPORTED"` / `"FAILED"`; `None` unless `conflict=True` |
| `si.error` | tuple | Solver's reason(s) on error — a `FAILED` conflict's reason rides this channel too |
| `si.ancillary` | Mapping | Solution-quality metrics (gap, bounds, node counts); schema-less — discover keys via `si.display()`, read with `.get(key)` |

**Where solution values live** depends on `solve_for(populate=)`:

| Setting | Results live | Access |
|---|---|---|
| `populate=True` (default) | Written back into model properties, for the rest of the solving process | `model.select()` with entity context — standard single-solve |
| `populate=False` | Solver-level only, for the rest of the solving process | `Variable.values(sol_index, ref)` on the `ProblemVariable` — scenario loops, multi-solve |

```python
# populate=True — canonical extraction: filter active binaries, alias, to_df
df = model.select(
    MachinePeriod.machine.machine_id.alias("machine_id"),
    MachinePeriod.period.pid.alias("period"),
    MachinePeriod.x_maintain.alias("maintained"),
).where(MachinePeriod.x_maintain > 0.5).to_df()

# populate=False — back-pointer attributes + values(sol_index, ref)
assign_var = problem.solve_for(Assignment.x, type="bin", populate=False)
problem.solve("highs")
if problem.solve_info().termination_status in ("OPTIMAL", "LOCALLY_SOLVED"):
    v = Float.ref()
    df = model.select(assign_var.assignment.worker.name.alias("worker"), v.alias("value")
        ).where(assign_var.values(0, v), v > 0.5).to_df()
```

**Extraction principles:** binaries filter `> 0.5` (MIP tolerance), continuous `> 1e-6`; scalar objective via `si.objective_value`; alias every column; integer columns come back as `Int128Array` — cast at extraction (`df["n"] = df["n"].astype("int64")`) before any pandas reduction. Per-pattern variations (multiple solutions, iterative, scenario extraction, back-pointer naming rules, Snowflake export): [solution-extraction-details.md](references/solution-extraction-details.md).

**Interactive solution values last only as long as the process that solved** (deployed results persist: Deploy-mode results). A new Python process, whether a follow-up script or the next question in a session, rebuilds the model without them, so reading them there means solving again. For a sweep or a long MIP, that repeats the whole solve. So after either, save the extracted frame, with each solve's or scenario's termination status and objective, before the script exits (`df.to_csv(...)`, or a Snowflake table as in [solution-extraction-details.md](references/solution-extraction-details.md) > Exporting Solution Results to Tables), and answer follow-up questions from that saved copy, looking for it before you solve again.

### Sensitivity & conflict attributes

Read the attributes `sensitivity=True` / `conflict=True` populate **straight off the objects `solve_for()` and `satisfy()` returned** — like `.name`, not through a separate API. Each is **single-valued** (no `sol_index`, unlike `Variable.values()`) and joins to its entity through the **back-pointer key**, never by parsing a name string.

| Accessor | Shape | Read like |
|---|---|---|
| `var.reduced_cost` / `con.shadow_price` | single-valued | `model.select(var.reduced_cost)` |
| `var.values(k, ref)` | indexed (needs `sol_index` + ref) | `where(var.values(k, ref))` |

**Variable attributes:** `reduced_cost` (Float; sign = objective sense × active bound; empty for MIP), `basis_status` (MOI status; absent for interior-point), `lower_in_conflict` / `upper_in_conflict` / `integrality_in_conflict` (predicates — *leads*, not proof; collapse `IN_CONFLICT` + `MAYBE_IN_CONFLICT`). **Constraint attributes:** `shadow_price` (∂obj/∂RHS; empty for MIP), `basis_status`, `in_conflict` (predicate, same lead semantics).

```python
food_vars = problem.solve_for(Food.amount, name=Food.name, lower=0)
floor = problem.satisfy(model.where(Nutrient).require((intake | 0) >= Nutrient.min), keyed_by={"nutrient": Nutrient})
problem.minimize(sum(Food.cost * Food.amount))       # sensitivity needs an objective
problem.solve("highs", sensitivity=True)
model.select(food_vars.food.name, food_vars.reduced_cost, food_vars.basis_status).inspect()
model.select(floor.nutrient.name, floor.shadow_price).inspect()
```

Reading a marginal or conflict flag **by entity** requires the constraint's grounding key to be **declared** at formulation time — `satisfy(..., keyed_by={"nutrient": Nutrient})`; a variable's back-pointer is automatic, a constraint's is not. Full `keyed_by` idiom: `rai-prescriptive-problem/references/constraint-formulation.md`. Dual economics and IIS reading in depth: [sensitivity-analysis.md](references/sensitivity-analysis.md), [conflict-analysis.md](references/conflict-analysis.md).

### Deploy-mode results

A Problem registered with `configure()` (`rai-prescriptive-problem` > Deploy Mode) has results only after a refresh, and each refresh re-solves, except a scheduled tick skipped because no source changed. Read them from a separate script that imports the model file, which must contain no queries: select the properties passed to `solve_for` directly, and read the status, objective and the rest of `SolveInfoData` with `problem.solve_info()`, which needs `problem.install_solve_info()` in the model file; `display()` likewise needs `install_display()`. Marginals and the `in_conflict` predicates stay internal, so a direct select of one fails. A rule that writes a value computed from a solved value or reduced cost onto a concept the Problem reads, such as `Item.double(Item.x * 2)`, does not work deployed: the deploy fails with `[Object naming] ... _INTERNAL_STORE_SolverVariables ... was not registered before it was rendered`. Put a value computed from solved values on a concept of its own instead: with `Report` identified by `id`, `model.define(Report.new(id=Item.id, double=Item.x * 2)).where(Item)` reads back deployed. Read marginals and conflict flags from an interactive solve; a relationship of your own defined from a total over all entities or a scalar such as `problem.objective_value()` also works deployed. `verify()` is for interactive solves. With `deployment.auto_deploy: true` the first query in a fresh process deploys first, so a read-only session sets `auto_deploy: false`. Request conflict detection at registration: `configure("highs", conflict=True)`. SQL consumers read the status from the `<name>_solve_info` view, and `problem.termination_status()` is usable in rules. The solver's own tables are internal.

**A table alone never says whether its plan is current or optimal** (observed on 1.31.1; the no-point row on 2.3.0 and 2.4.0):

| Last refresh | Plan tables | The only marker |
|---|---|---|
| Solver returned no point (`num_points` 0), e.g. INFEASIBLE | No values written: a `solve_for` property has no rows and its deployed view is empty. A select of the property, such as `model.select(Factory.id, Factory.x_produce)`, still returns a row per entity with a null value | `num_points` 0, not the status alone: an INFEASIBLE solve can return a point. For INFEASIBLE with `configure(..., conflict=True)`, `conflict_status` `CONFLICT_FOUND` and the conflict predicates populated, or `NOT_SUPPORTED` / `FAILED` (Infeasible diagnosis) |
| Solver hit `time_limit_sec` and returned a point | The point the solver stopped at, shaped exactly like an optimal plan | `termination_status` TIME_LIMIT; the plan is usable only if `solve_info().primal_status` is FEASIBLE_POINT |
| Refresh failed before the solver began writing results (e.g. the PAT was removed or expired: `job could not be created (RAIERR:1000)`) | **The previous successful run's results and everything derived from them**, the status included | Only the refresh state: `REFRESH_STATUS()` reports `FAILED` with the error |

So before trusting a plan, check that `CALL <internal_schema>.REFRESH_STATUS()` reports `SUCCEEDED` and that `termination_status` is one you accept (Status Interpretation: on MiniZinc, an `OPTIMAL` whose `si.solve_time_sec` reached the limit is a cut-off incumbent). Outputs are rewritten table by table, so a read that overlaps a refresh can mix two runs. The script below rejects a read once the status shows a refresh started, but a refresh can record its start after its first writes, so for a read that must be consistent also make sure no refresh can start during it (no schedule due, no manual refresh). A read script next to the user's deploy-mode model file (here the Quick Reference model of `rai-prescriptive-problem`, completed with its imports and sources and registered with `configure()`):

```python
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE); sys.path.insert(0, HERE)   # finds raiconfig.yaml and model.py from any working directory
from relationalai.config import SnowflakeConnection, create_config
from model import model, Lane, problem   # the model file calls problem.install_solve_info()

session = create_config().get_session(SnowflakeConnection)
def refresh_state():
    return [(r["SCHEDULE_NAME"], r["STATUS"], r["LAST_RUN_STARTED_AT"], r["ERROR"])
            for r in session.sql("CALL <internal_schema>.REFRESH_STATUS()").collect()]
before = refresh_state()
if not before or any(status != "SUCCEEDED" for _, status, _, _ in before):   # the tables may hold an older plan
    sys.exit(f"plan not current: {before}")
si = problem.solve_info()   # termination_status None until a refresh has solved
if (si.error or si.termination_status not in ("OPTIMAL", "TIME_LIMIT")
        or si.primal_status != "FEASIBLE_POINT"):
    sys.exit(f"no usable plan:\n{si}")
df = model.select(Lane.item_id, Lane.src_id, Lane.flow).to_df()
if refresh_state() != before:                                   # a refresh started during the read
    sys.exit("a refresh ran during the read; read again")
print(df)
print(si)   # gap and the rest; judge them by Status Interpretation
```

### Post-solve constraint verification

`problem.verify(*fragments)` temporarily installs the original `model.require(...)` fragments as ICs at IC strictness (tighter than solver tolerance) — useful for exact solvers (HiGHS MIP, MiniZinc). It checks `termination_status` first and cleans up in a `finally`. A violation is a `ModelWarning` ("Requirements not met"), never an exception. Known silent limitation on solver-only-IC bodies: see Common Pitfalls.

**Every IC check is silent unless the config sets `compiler: require_mode: report`** (in `raiconfig.yaml`, or `cfg.compiler.require_mode = "report"` on a `relationalai.config.create_config()` object passed as `Model(..., config=cfg)`; the default is `ignore`). That covers `verify()`, a post-solve `model.require(...)` and the engine-side status check above: under the default, a violated one prints nothing. The SQL backend never reports them, even with `report`.

---

## Status Interpretation

| Status | Meaning | Action |
|---|---|---|
| `OPTIMAL` | Best solution within tolerance (~1e-6 LP, 0.01% MIP gap). **MiniZinc** also reports it when `time_limit_sec` cuts the search off after finding a solution: if `si.solve_time_sec` reached the limit, read it as `TIME_LIMIT` ([solver-parameters.md](references/solver-parameters.md) > `solution_limit` semantics) | Quality assessment, then explain |
| `INFEASIBLE` | No solution satisfies all constraints | Diagnose before presenting — see Infeasible diagnosis |
| `DUAL_INFEASIBLE` | Unbounded (the status string is not `"UNBOUNDED"`) | See Unbounded diagnosis |
| `TIME_LIMIT` | Stopped at the limit; it holds a solution only if `si.primal_status == "FEASIBLE_POINT"` | Read the gap from `si.ancillary` with `.get()` (absent when the solver reports none; `si.display()` lists the keys). Gap < 1%: near-optimal; 1-5%: good; > 10%: uncertain — more time, tighter Big-M, symmetry breaking, or simplify |
| `OTHER_ERROR` (or another error status) | Solver or service error; an unsupported solver option also ends here without raising | Check `si.error`; expression/property fixes → `rai-prescriptive-problem`. A `solve()` that raised left `solve_info()` on the previous solve: read the exception instead |

A non-optimal status is information, not necessarily failure: INFEASIBLE on a probe constraint set is a valid feasibility-boundary test, and TIME_LIMIT with gap < 5% and sensible values is presentable as near-optimal ("is a 2% improvement worth 10 more minutes?"). **Iterate** on INFEASIBLE-without-clear-conflict, DUAL_INFEASIBLE, gap > 10%, or trivial solutions; **accept** OPTIMAL, gap < 5%, or intentional probes.

### Infeasible diagnosis

**Localize with `solve(conflict=True)` first** — one solve returns the IIS, a *minimal* set of constraints and bounds that cannot all hold, read as bare predicates joined by key:

```python
problem.solve("highs", conflict=True)   # upfront, or as a re-solve after an INFEASIBLE plain solve
si = problem.solve_info()
if si.conflict_status == "CONFLICT_FOUND":
    model.select(coverage.shift.name, coverage.shift.min_coverage).where(coverage.in_conflict).inspect()
```

Each flagged member is a lead, not proof: relax one and re-solve to confirm; other independent conflicts may remain. `NO_CONFLICT_EXISTS` means this solve found the model feasible, so the earlier INFEASIBLE came from a different formulation or data state. `NOT_SUPPORTED` / `FAILED` (read `si.error`) → check total demand vs capacity, contradictory constraints (`x >= 10`, `x <= 5`) and lower > upper bounds, then bisect by rebuilding the Problem with one `satisfy()` or bound removed at a time (no removal API). After localizing, present trade-offs: softening the conflicting constraint into a penalized objective term is often more useful than diagnosis alone. Details: [conflict-analysis.md](references/conflict-analysis.md).

### Unbounded (DUAL_INFEASIBLE) diagnosis

(1) All variables bounded (upper bounds for maximize, lower for minimize)? (2) Budget/capacity constraints present? (3) Objective direction right? (4) Coefficient signs right? (5) Can a penalty term turn into a reward — `100 * (demand - fulfilled)` with `fulfilled` unbounded above pays for over-serving without limit?

### Audit / witness mode — status-aware verdict (CSP-style)

When the question is "does the property hold?", the answer is the termination status — **inverting** MIP intuition:

| Termination status | Audit verdict |
|--------------------|---------------|
| `INFEASIBLE` | **PASS** — no configuration violates the property |
| `OPTIMAL` / `SOLUTION_LIMIT` | **FAIL** — a violating configuration exists; extract witnesses |
| `TIME_LIMIT`, error, `LOCALLY_SOLVED` on a CSP | **INCONCLUSIVE** — search not exhausted; never report as PASS |

**`num_points() == 0` does not prove the property holds** — the solver may have crashed or timed out. Status first, always. Full pattern: `rai-prescriptive-problem/references/csp-formulation.md` § 5 and its `audit_witness.py` example.

---

## Solvability Ladder

Progressive quality gates — each level subsumes the previous. Use it to classify where a formulation stands and what to fix next; report against it ("reaches optimal but fails non-trivial — all-zero, missing forcing constraints").

| Level | Gate | Check | Usual root causes when it fails |
|-------|------|-------|---------------------------------|
| **generates** | Syntactically valid PyRel | Parses | Syntax error; a concept or property that doesn't exist (check `inspect.schema(model)`) |
| **compiles** | `display()` succeeds | Variables, constraints, objective registered | Operand type mismatch (Float vs Integer) in `solve_for` / `satisfy` / the objective; a `name=[]` part that resolves to an entity instead of a scalar |
| **solves** | Solver returns any status without crash | `solve()` completes; `solve_info()` has a status | `solve()` raised (read the exception); an error status (read `si.error`) |
| **optimal** | Proven optimum (or acceptable gap) | `OPTIMAL` (on MiniZinc, only with `si.solve_time_sec` under the limit), or `TIME_LIMIT` with gap < 5% | INFEASIBLE, DUAL_INFEASIBLE, or a time limit with a wide gap (Status Interpretation) |
| **non-trivial** | Meaningful activity | Objective ≠ 0, non-zero ratio > 1%, not all at bounds | No forcing constraint, or one whose joins match zero rows; variable sets never linked; RHS data unpopulated |
| **meaningful** | Actionable decisions | Domain-specific: scale matches demand, coverage complete, flows balance | Unit mismatch in data; one entity absorbs everything; objective sense flipped; required entities missing from entity creation |

Diagnose at the **first** failed level: fixing an upstream failure often clears the downstream ones.

---

## Quality Assessment

An "optimal" status can decorate a trivially empty problem. Type-specific expectations: resource allocation → non-zero allocations near budget; network flow → balanced non-zero arcs; scheduling → every task covered; pricing → differentiated prices; multi-period → non-trivial quantities across periods.

**Trivial-solution signatures:**
1. **All-zero** (non-zero ratio < 1%): "do nothing" is cheapest — missing forcing constraints.
2. **Objective = 0 on minimize**: forcing constraints missing or their joins matched zero rows.
3. **All binaries same value**: no meaningful differentiation — check costs differ and cardinality constraints exist.
4. **One entity absorbs everything**: missing balance/fairness constraints or extreme cost differentials.
5. **All variables at bounds** (≥ 90%): at lower → constraint joins matched zero rows; at upper → capacity too tight or maximize without caps.

**Diagnosis:** find what should force activity, locate that requirement's data in the model, and link the variable sums to it through the right relationship path — navigate FROM the `.per()` entity (`Demand.customer.site`, not `Customer.site`). Fix broken join paths rather than adding aggregate workarounds. Formulation-side localization: `rai-prescriptive-problem/references/diagnostic-workflow.md`; forcing-constraint patterns: `rai-prescriptive-problem/references/constraint-formulation.md` > Forcing constraints.

**Reasonableness (domain judgment):** quantities match demand scale? flows within known capacity? assignments geographically sensible? objective in a plausible range? no values > 1e10? **Interpretability:** decision-variable attributes carry an `x_` prefix — translate to business language in all user-facing prose (`x_flow` → "units shipped"); code samples stay technical.

---

## Result Explanation Guide

Explanation is the return leg of bidirectional translation: the solver produced math; translate it back to business language. Present in order: **(1) problem context** (2-3 sentences), **(2) what was decided** (lead with the actionable output; objective in business terms), **(3) why these decisions** (which constraints and costs drove each selection/exclusion — answer "why was X selected?", "what's preventing Z?" with actual entity names), **(4) solution quality** (non-triviality, red flags), **(5) business impact**, **(6) next steps**. Map extended (cross-product) decision concepts back to their base entities.

For *why* a constraint binds or an option was excluded: `sensitivity=True` gives exact marginals on LP/QP (a constraint's `shadow_price` = one more unit of RHS; a variable's `reduced_cost` = objective marginal at its bound). For MIP (no duals) or structural changes, reason from binding-constraint identification and scenario deltas. Frame in the decision maker's entities, never variable indices.

---

## Sensitivity Analysis

Two tools answer "what if an assumption changes," and they don't substitute:

- **Exact marginals at the optimum** — `solve(sensitivity=True)`: LP/QP duals, *local first-order* rates at the current optimum. No coefficient/RHS *ranging* — a marginal gives the rate, not the range it holds over. [sensitivity-analysis.md](references/sensitivity-analysis.md).
- **Finite / structural what-if** — scenario sweeps and Pareto frontiers: finite changes, MIP models, structural shifts. Present as scenario comparison tables, not derivatives.

Duals *rank* what to perturb; scenarios *quantify* the result. Treat scenarios as a default post-solve step — after every solve, proactively suggest 1-2 variations based on binding constraints. Prioritize parameters that are uncertain, controllable, or high-impact (a parameter is **critical** if small changes flip selected entities, move the objective > 5% per 10% variation, or flip constraint status).

**Sweep semantics — vary exactly what's named.** A sweep varies the named parameter(s); every other constant, boundary, and anchor stays fixed. When the swept parameter sits inside a larger definition (a tier partition, a derived bound), restate the full definition at each value and confirm only the named parameter moved. Reuse a **derived artifact** (a first-class object an earlier step wrote back — a subtype, a computed property) by referencing it; **re-derive a structural constant** (a number a sibling analysis chose — band width, offset, cap multiplier) from the current task rather than copying it. If wording admits multiple readings, choose the minimal-change reading and state it in one line.

**A discontinuity is a finding about your assumptions until verified.** When one sweep point flips status or steps the objective while neighbors don't, identify which modeling choice creates the break; test whether a plausible alternative reading removes it, and if so report both readings.

**Strategic vs operational:** one-time planning → Pareto frontier (stakeholders pick a point; "the knee is where improving one goal starts costing disproportionately in the other"); recurring operations → weighted objectives with tunable weights. If the sweep was dual-guided (`sensitivity=True` on LP/QP), the ε-bound's `shadow_price` is the *exact* frontier slope at each point, and the frontier validates relationally (non-dominance, monotone-dual convexity): [sensitivity-analysis.md](references/sensitivity-analysis.md) and [examples/frontier_relational_validation.py](examples/frontier_relational_validation.py).

---

## Common Pitfalls

| Mistake | Cause | Fix |
|---------|-------|-----|
| Presented a plan/formulation as the result | Solve still running or backgrounded — no terminal status or values ever read | A finished solve is the precondition: status + objective + values first |
| Zero objective on minimize | Missing forcing constraints | Add `(sum(Decision.x).where(Decision.entity == Entity).per(Entity) \| 0) >= Entity.demand`; joins matching zero rows are the sibling cause |
| Infeasible: demand > capacity | Total demand exceeds supply | Slack/penalty variables or relax demand |
| Silent: `problem.termination_status == "OPTIMAL"` always False | No parens — bound method compared to a string | Engine-side: `problem.termination_status()` (parens) in `require()`; Python-side: `si.termination_status` (no parens) |
| `AttributeError` on `solve()` return value | `solve()` returns `None` | `solve_info()` for status; `model.select()` / `Variable.values()` for values |
| Silent: extraction without a usable solution returns empty df / `None` objective, or an infeasible point's values | Loop extracts without checking status | Guard: skip unless `si.termination_status in ("OPTIMAL", "LOCALLY_SOLVED")`. To report a `TIME_LIMIT` incumbent, also accept `TIME_LIMIT` with `si.primal_status == "FEASIBLE_POINT"`, but not when comparing scenarios, where an incumbent's gap reads as a scenario effect. On MiniZinc, an `OPTIMAL` whose `si.solve_time_sec` reached the limit is such a `TIME_LIMIT` incumbent |
| Multi-solution overclaim | `solution_limit=K` returns up to K **distinct feasible** solutions on MiniZinc — neither ranked nor diversity-maximized — and one point on HiGHS, possibly from a search the limit stopped early | Document the semantics; for top-K re-solve K times with previous-best as constraint. [solver-parameters.md](references/solver-parameters.md) > `solution_limit` semantics |
| Silent: `verify()` OK on solver-only-IC bodies (`implies` / `all_different`) even when violated | Verify engine can't ground wire-format constraint relations; documented limitation | Mixed constraints → `verify()` + post-solve assertions on solver-only ICs; all-solver-only or `populate=False` → skip `verify()`. `rai-prescriptive-problem/references/csp-formulation.md` § 6 |
| Audit misread: `num_points() == 0` as "property holds" | Zero points can mean crash/time-limit | Status first; only `INFEASIBLE` proves PASS (see Audit / witness mode) |
| Marginal reads empty on LP/QP | `sensitivity=True` not requested on that solve | Re-solve the same Problem with `sensitivity=True`, then read |
| Marginal still empty with `sensitivity=True` | Non-optimal solve (no duals) or MIP (integer models have none; warning fires) | Check status first; if OPTIMAL and empty, it's a MIP — use scenarios / binding-constraint reasoning |
| Empty `basis_status` | Interior-point (Ipopt) has no simplex basis | Expected; use marginals, or a simplex solver if a basis is needed |
| `conflict=True` confused with `sensitivity=True` | Conflict populates `in_conflict` predicates, not marginals; sensitivity the reverse | Request the one matching the question; confirm which ran from `si.conflict` / `si.sensitivity` / `si.conflict_status` — an always-False `in_conflict` can equally mean `NO_CONFLICT_EXISTS`, `NOT_SUPPORTED`, or "not in this (non-unique) IIS" |
| Dual sign assumed from objective sense alone | `shadow_price` sign = objective sense × constraint direction; `reduced_cost` sign = objective sense × active bound | Read each marginal's sign from both factors: [sensitivity-analysis.md](references/sensitivity-analysis.md) § Sign convention |
| Asserting `reduced_cost > 0` for every unused option | The converse holds only under a unique optimum; degeneracy allows `≈ 0` on unused options | Assert only the always-true directions: in use ⇒ `reduced_cost ≈ 0`; nonzero ⇒ at a bound |
| `solve(sensitivity=True)` on an objectiveless model → `ValueError` | Duals are objective marginals | `conflict=True` for pure feasibility / CSP — it needs no objective |
| `in_conflict` / `*_in_conflict == False` read as "not involved" | The IIS is one minimal subset, not unique; `False` = "not in this subset" (and `True` may be a "maybe") | Treat only `True` as a lead; confirm non-involvement by relaxing and re-solving |
| Constraint family without a declared key | Back-pointers are declared, not inferred (`name=` is display-only) | `satisfy(..., keyed_by={"nutrient": Nutrient})` at formulation time; read via `con.nutrient` |
| `FDError` on a `keyed_by` constraint | Declared keys don't uniquely determine the instance (family wider than key, or two conjuncts sharing keys) | Add missing key(s), or split multi-conjunct `require` into one `satisfy` per conjunct |
| Sweep moves an unnamed boundary with the swept threshold | Structure (band width, offset) inherited from a sibling analysis instead of re-derived | Vary only the named parameter; restate the partition at each value; state the chosen reading (see Sensitivity Analysis) |
| Silent: missing or null data leaves variables / constraints ungrounded, or makes the solve INFEASIBLE | A null produces no tuple, so a variable grounds no row for that entity; a constraint row with no value cannot hold, so the problem is infeasible | Completeness checks before solve: `rai-prescriptive-problem/references/pre-solve-validation.md` |
| Different plan on re-run, same objective | Alternate optima | Add a tie-breaking secondary term or symmetry-breaking constraints if one plan must be reproducible |

---

## Examples

| Pattern | Description | File |
|---|---|---|
| Scenario Concept results | Results in ontology via `model.select(Scenario.name, ...)`, per-scenario aggregation | [examples/scenario_concept_extraction.py](examples/scenario_concept_extraction.py) |
| Loop-based results | `Variable.values()`, status/objective access, scenario comparison table | [examples/loop_based_extraction.py](examples/loop_based_extraction.py) |
| Scenario Concept (parameter sweep) | Scenario as data concept, single solve, multi-arg variables | [examples/scenario_concept_parameter_sweep.py](examples/scenario_concept_parameter_sweep.py) |
| Scenario Concept (multi-binary MILP) | Binary variables indexed by Scenario, cross-variable budget | [examples/scenario_concept_milp.py](examples/scenario_concept_milp.py) |
| Scenario Concept (CSP) | Scenario indexing integer decisions; one MiniZinc solve over all scenarios | [examples/scenario_concept_csp.py](examples/scenario_concept_csp.py) |
| Entity exclusion (disruption) | Loop + `where=[]` with `!=` filter, `populate=False` | [examples/entity_exclusion_disruption.py](examples/entity_exclusion_disruption.py) |
| Partitioned sub-problems | Loop + `where=[]` per partition, `populate=False` | [examples/partitioned_iteration_scenarios.py](examples/partitioned_iteration_scenarios.py) |
| Pareto frontier analysis | Tradeoff table (secant + exact shadow-price), knee detection, regime shifts | [examples/pareto_frontier_analysis.py](examples/pareto_frontier_analysis.py) |
| Frontier relational validation | Swept points as a `FrontierPoint` concept; non-dominance/convexity/slope ICs | [examples/frontier_relational_validation.py](examples/frontier_relational_validation.py) |
| Marginals by key | `reduced_cost`/`shadow_price`/`basis_status` joined via `keyed_by` back-pointers | [examples/marginals_by_key_extraction.py](examples/marginals_by_key_extraction.py) |
| IIS membership by key | `solve(conflict=True)`; `con.in_conflict` joined by key, gated on `conflict_status` | [examples/iis_membership_extraction.py](examples/iis_membership_extraction.py) |

---

## Reference files

| Reference | Description | File |
|-----------|-------------|------|
| Solution extraction details | Engine-side accessor table, `populate=` variations, back-pointer naming rules, Snowflake export | [solution-extraction-details.md](references/solution-extraction-details.md) |
| Sensitivity analysis | Dual economics, sign rules, key-join idiom, sweeps, Pareto construction, dual-guided frontiers | [sensitivity-analysis.md](references/sensitivity-analysis.md) |
| Conflict (IIS) analysis | `in_conflict` membership, `conflict_status` vocabulary, joining conflicts to entities | [conflict-analysis.md](references/conflict-analysis.md) |
| Solver parameters | Solver-specific kwargs (HiGHS/Gurobi/Ipopt), `solution_limit` semantics, tuning, warm starting, which solvers yield duals/basis/IIS | [solver-parameters.md](references/solver-parameters.md) |

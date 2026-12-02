"""Call cpp/plan.dll. No Python planner."""

from __future__ import annotations

from elf.model import Dag, Plan


def candidate_plans(have: set[int], target: int, limit: int, route: str = "loose", later=()) -> list[Plan]:
    """One plan for `target`, or a failure. Empty only when the number is already held."""
    if target in have:
        return [[]]
    from elf.fast import plan
    found = plan(have, target, limit)
    if not found:
        raise ValueError(f"cpp plan.dll returned no plan for {target}")
    return [found]


def apply_plan(dag: Dag, plan: Plan, limit: int) -> Dag:
    """Write the steps onto the DAG. Later targets can reuse the new numbers."""
    if not plan:
        return dag
    dag.apply_plan(plan, limit)
    return dag


def cover_target(dag: Dag, target: int, limit: int, route: str = "loose", later=()) -> Dag:
    """Make `target` exist in the DAG. Does nothing if it is already there."""
    if target in dag:
        return dag
    have = set(dag.values)
    plans = candidate_plans(have, target, limit, route, later)
    dag.apply_plan(plans[0], limit)
    if target not in dag:
        raise ValueError(f"plan did not produce {target}")
    return dag
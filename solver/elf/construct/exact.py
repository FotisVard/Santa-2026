"""Pick the shortest small plan that creates one missing number."""

from __future__ import annotations

from elf.construct.backward import plan_binary, plan_factor
from elf.construct.closure import plan_forward
from elf.model import Dag, Plan, compute


def apply_plan(dag: Dag, plan: Plan, limit: int) -> Dag:
    for value, op, left, right in plan:
        if value in dag:
            continue
        if left not in dag or right not in dag:
            raise ValueError(f"plan uses {left} or {right} before it exists")
        got = compute(op, dag.values[dag.index_of(left)], dag.values[dag.index_of(right)], limit)
        if got != value:
            raise ValueError(f"plan claimed {left} {op} {right} = {value}, got {got}")
        dag.add(value, op, dag.index_of(left), dag.index_of(right))
    return dag


def _adjusted(plan: Plan, route: str) -> float:
    extra = 0.0
    if route == "tight":
        for _value, op, left, right in plan:
            if op == "*" and left > 1 and right > 1:
                extra += 0.25
    return len(plan) + extra


def _rank(plan: Plan, route: str, later: tuple[int, ...] | list[int]) -> tuple[float, int]:
    cost = _adjusted(plan, route)
    bonus = 0.0
    for value, _op, _left, _right in plan:
        hits = 0
        for other in later:
            if other == value or (value > 1 and other % value == 0):
                hits += 1
        bonus += 0.25 * hits
    # Reuse breaks ties. It must not replace a shorter plan with a longer one.
    return (cost - min(bonus, 0.9), len(plan))


def candidate_plans(
    have: set[int],
    target: int,
    limit: int,
    route: str = "loose",
    later: tuple[int, ...] | list[int] = (),
) -> list[Plan]:
    if target in have:
        return [[]]
    found: list[Plan] = []
    depth = 5 if route == "tiny" else 4
    forward = plan_forward(have, target, limit, depth=depth, keep=28)
    if forward is not None:
        found.append(forward)
    binary = plan_binary(have, target, limit)
    if binary is not None:
        found.append(binary)
    factored = plan_factor(have, target, limit, depth=2)
    if factored is not None:
        found.append(factored)
    unique: list[Plan] = []
    seen: set[tuple] = set()
    for plan in found:
        key = tuple(plan)
        if key in seen:
            continue
        seen.add(key)
        unique.append(plan)
    unique.sort(key=lambda plan: _rank(plan, route, later))
    return unique[:3]


def cover_target(
    dag: Dag,
    target: int,
    limit: int,
    route: str = "loose",
    later: tuple[int, ...] | list[int] = (),
) -> Dag:
    if target in dag:
        return dag
    plans = candidate_plans(set(dag.values), target, limit, route, later)
    if not plans:
        raise ValueError(f"no legal plan for {target}")
    apply_plan(dag, plans[0], limit)
    if target not in dag:
        raise ValueError(f"plan did not produce {target}")
    return dag


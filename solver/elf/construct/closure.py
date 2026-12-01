"""Values you can reach in a few steps from numbers you already have."""

from __future__ import annotations

from functools import lru_cache

from elf.model import OPS, Dag, Plan, Puzzle, compute


def _score(value: int, target: int) -> float:
    if value == target:
        return -1e18
    score = 0.0
    if value > target:
        if value % target == 0:
            score -= 200
        score += 50 + value / target
    else:
        if value > 0 and target % value == 0:
            score -= 100
        score += (target - value) / target
    score += value.bit_length() * 0.01
    return score


def _reconstruct(target: int, came: dict[int, tuple[str, int, int]], have: set[int]) -> Plan:
    plan: Plan = []
    seen = set(have)
    stack: list[int] = []

    def walk(value: int) -> None:
        if value in seen:
            return
        if value not in came:
            raise KeyError(value)
        if value in stack:
            raise ValueError("cycle in forward plan")
        stack.append(value)
        op, left, right = came[value]
        walk(left)
        walk(right)
        plan.append((value, op, left, right))
        seen.add(value)
        stack.pop()

    walk(target)
    return plan


def _trim(values: list[int], target: int, cap: int) -> list[int]:
    chosen: list[int] = []
    seen: set[int] = set()
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        chosen.append(value)
    chosen.sort(key=lambda value: _score(value, target))
    return chosen[:cap]


def _forward_search(
    have: set[int], target: int, limit: int, depth: int, keep: int, partner_cap: int = 30
) -> Plan | None:
    """Grow a pool of computed numbers and combine those with each other."""
    from elf.fast import available, plan_forward as native_plan

    if available():
        native = native_plan(have, target, limit, depth, keep, partner_cap)
        if native is not False:
            return native
    if target in have:
        return []
    if target <= 0 or target > limit:
        return None
    came: dict[int, tuple[str, int, int]] = {}
    known = set(have)
    seeds = list(have)
    frontier = list(have)
    discovered_pool: list[int] = []
    for _layer in range(depth):
        discovered: list[int] = []
        discovered_part = _trim(discovered_pool, target, partner_cap)
        partners: list[int] = []
        seen_partner: set[int] = set()
        for value in seeds + discovered_part:
            if value not in seen_partner:
                seen_partner.add(value)
                partners.append(value)
        seen_pairs: set[tuple[str, int, int]] = set()
        for left in frontier:
            candidates = [("+", left, left), ("*", left, left)]
            for right in partners:
                for op in OPS:
                    candidates.append((op, left, right))
                    if left != right:
                        candidates.append((op, right, left))
            for op, a, b in candidates:
                if a <= 0 or b <= 0 or (op, a, b) in seen_pairs:
                    continue
                seen_pairs.add((op, a, b))
                result = compute(op, a, b, limit)
                if result is None or result in known:
                    continue
                known.add(result)
                came[result] = (op, a, b)
                discovered.append(result)
                if result == target:
                    return _reconstruct(target, came, have)
        if not discovered:
            break
        discovered.sort(key=lambda value: _score(value, target))
        frontier = discovered[:keep]
        discovered_pool = _trim(discovered_pool + frontier, target, partner_cap)
    return None


@lru_cache(maxsize=4096)
def _cached_forward(
    have: tuple[int, ...], target: int, limit: int, depth: int, keep: int, partner_cap: int
) -> tuple[tuple[int, str, int, int], ...] | None:
    plan = _forward_search(set(have), target, limit, depth, keep, partner_cap)
    if plan is None:
        return None
    return tuple(plan)


def plan_forward(
    have: set[int],
    target: int,
    limit: int,
    depth: int = 4,
    keep: int = 24,
    partner_cap: int = 30,
) -> Plan | None:
    if target in have:
        return []
    if len(have) <= 40:
        cached = _cached_forward(tuple(sorted(have)), target, limit, depth, keep, partner_cap)
        if cached is None:
            return None
        return list(cached)
    return _forward_search(have, target, limit, depth, keep, partner_cap)


def dag_from_exhaustive(puzzle: Puzzle, cap: int = 2000) -> Dag | None:
    """When every legal number is small, close the whole set and keep the ancestors of the targets."""
    if puzzle.value_limit > 300 or max(puzzle.targets, default=0) > 300:
        return None
    came: dict[int, tuple[str, int, int]] = {}
    seen = set(puzzle.starting_values)
    pool = list(seen)
    for _layer in range(12):
        new_values: list[int] = []
        for left in pool:
            for right in pool:
                for op in OPS:
                    result = compute(op, left, right, puzzle.value_limit)
                    if result is None or result in seen:
                        continue
                    seen.add(result)
                    came[result] = (op, left, right)
                    new_values.append(result)
                    if len(seen) >= cap:
                        break
                if len(seen) >= cap:
                    break
            if len(seen) >= cap:
                break
        if len(seen) >= cap:
            break
        pool = list(seen)
        if not new_values or all(target in seen for target in puzzle.targets):
            break
    if any(target not in seen and target not in puzzle.seed_set for target in puzzle.targets):
        return None
    dag = Dag.from_seeds(puzzle.starting_values)
    have = set(dag.values)

    def walk(value: int) -> None:
        if value in have:
            return
        op, left, right = came[value]
        walk(left)
        walk(right)
        dag.add(value, op, dag.index_of(left), dag.index_of(right))
        have.add(value)

    for target in puzzle.targets:
        if target not in have:
            walk(target)
    return dag
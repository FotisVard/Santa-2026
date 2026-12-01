"""Build a number from the other direction: factors, gaps, and the binary method."""

from __future__ import annotations

from elf.model import Dag, Plan, Puzzle, compute

def binary_length(target: int, have: set[int]) -> int:
    if target in have:
        return 0
    if target <= 0:
        return 10**9
    cost = target.bit_length() + bin(target).count("1") - 2
    if 1 not in have:
        cost += 1
    return max(cost, 0)


def plan_binary(have: set[int], target: int, limit: int) -> Plan | None:
    """Double-and-add, the method that always works when the target fits under the ceiling."""
    from elf.fast import plan_binary as compiled_binary

    compiled = compiled_binary(have, target, limit)
    if compiled is not False:
        return compiled
    if target in have:
        return []
    plan: Plan = []
    owned = set(have)
    if 1 not in owned:
        seed = min(have)
        made = compute("/", seed, seed, limit)
        if made != 1:
            return None
        plan.append((1, "/", seed, seed))
        owned.add(1)
    if target == 1:
        return plan
    acc = 1
    for bit in bin(target)[3:]:
        doubled = acc * 2
        if doubled > limit:
            return None
        if doubled not in owned:
            plan.append((doubled, "+", acc, acc))
            owned.add(doubled)
        acc = doubled
        if bit == "1":
            added = acc + 1
            if added > limit:
                return None
            if added not in owned:
                plan.append((added, "+", acc, 1))
                owned.add(added)
            acc = added
    if acc != target:
        return None
    return plan


def plan_factor(have: set[int], target: int, limit: int, depth: int = 2) -> Plan | None:
    """target = quotient * factor, with the quotient built the same way, if that is shorter."""
    from elf.fast import plan_factor as compiled_factor

    compiled = compiled_factor(have, target, limit, depth)
    if compiled is not False:
        return compiled
    if target in have:
        return []
    best = plan_binary(have, target, limit)
    if best is None or depth <= 0:
        return best
    best_len = len(best)
    divisors = [factor for factor in have if factor > 1 and target % factor == 0 and target // factor != target]
    divisors.sort()
    for factor in divisors[:12]:
        quotient = target // factor
        if quotient <= 0 or quotient > limit:
            continue
        sub = plan_binary(have, quotient, limit) if depth == 1 else plan_factor(have, quotient, limit, depth - 1)
        if sub is None:
            continue
        plan = list(sub) + [(target, "*", quotient, factor)]
        if len(plan) < best_len:
            best = plan
            best_len = len(plan)
    return best

def baseline_dag(puzzle: Puzzle) -> Dag:
    """Backup recipe: make 1, then double-and-add every missing target. Always legal when the targets fit."""
    dag = Dag.from_seeds(puzzle.starting_values)
    missing = sorted(set(puzzle.targets) - set(dag.values))
    for target in missing:
        if target in dag:
            continue
        plan = plan_binary(set(dag.values), target, puzzle.value_limit)
        if plan is None:
            raise ValueError(f"{puzzle.id}: binary method cannot build {target}")
        dag.apply_plan(plan, puzzle.value_limit)
    return dag
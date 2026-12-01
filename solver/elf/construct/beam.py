"""Keep several partial recipes and always extend the ones that still look cheap."""

from __future__ import annotations

import random

from elf.construct.backward import binary_length
from elf.construct.exact import apply_plan, candidate_plans, cover_target
from elf.model import Dag, Puzzle, Sketch
from elf.structure.route import shared_numbers



def _estimate(target: int, values: list[int], limit: int) -> int:
    have = set(values)
    if target in have:
        return 0
    best = binary_length(target, have)
    for value in values:
        if value > 1 and target % value == 0:
            quotient = target // value
            if 0 < quotient <= limit:
                best = min(best, 1 + binary_length(quotient, have))
        if value < target:
            best = min(best, 1 + binary_length(target - value, have))
        elif value > target:
            best = min(best, 1 + binary_length(value - target, have))
    return best


def _smoothness(target: int) -> tuple[int, int]:
    cofactor = target
    for prime in (2, 3, 5, 7, 11, 13):
        while cofactor % prime == 0 and cofactor != prime:
            cofactor //= prime
    return (cofactor, target)


def _fixed_order(puzzle: Puzzle, sketch: Sketch, mode: str, rng: random.Random) -> list[int]:
    missing = [target for target in puzzle.targets if target not in puzzle.seed_set]
    if mode == "smooth":
        return sorted(set(missing), key=_smoothness)
    if mode == "reverse":
        return sorted(set(missing), reverse=True)
    if mode == "shuffle":
        ordered = sorted(set(missing))
        rng.shuffle(ordered)
        return ordered
    if mode == "cluster":
        seen: set[int] = set()
        ordered: list[int] = []
        for group in sketch.clusters:
            for target in sorted(group):
                if target not in puzzle.seed_set and target not in seen:
                    ordered.append(target)
                    seen.add(target)
        for target in sorted(set(missing)):
            if target not in seen:
                ordered.append(target)
        return ordered
    return sorted(set(missing))


def _live_width(dag: Dag) -> int:
    """How many numbers have to exist at the same moment, in recipe order."""
    count = len(dag.values)
    if count == 0:
        return 0
    last = list(range(count))
    for index, recipe in enumerate(dag.recipe):
        if recipe is None:
            continue
        _op, left, right = recipe
        last[left] = index
        last[right] = index
    dying: list[list[int]] = [[] for _ in range(count)]
    for node, end in enumerate(last):
        dying[end].append(node)
    live = dag.n_seeds
    width = live
    for index in range(dag.n_seeds, count):
        live += 1
        if live > width:
            width = live
        live -= len(dying[index])
    return width


def _pressure(dag: Dag, registers: int) -> int:
    # Leave a few registers free. A recipe that needs all 48 at once spills.
    return max(0, _live_width(dag) - max(8, registers - 8))


def _keep(states: list[Dag], width: int, puzzle: Puzzle) -> list[Dag]:
    best: dict[frozenset[int], Dag] = {}
    for dag in states:
        key = frozenset(dag.values)
        current = best.get(key)
        if current is None or len(dag.values) < len(current.values):
            best[key] = dag
    by_covered: dict[tuple[int, ...], Dag] = {}
    for dag in best.values():
        covered = tuple(target for target in puzzle.targets if target in dag)
        current = by_covered.get(covered)
        if current is None or _better(dag, current, puzzle):
            by_covered[covered] = dag
    ranked = sorted(by_covered.values(), key=lambda dag: _order(dag, puzzle))
    if len(ranked) < width:
        chosen = set(id(dag) for dag in ranked)
        rest = [dag for dag in best.values() if id(dag) not in chosen]
        rest.sort(key=lambda dag: _order(dag, puzzle))
        ranked.extend(rest[: width - len(ranked)])
    return ranked[:width]


def _order(dag: Dag, puzzle: Puzzle) -> tuple[int, int, int]:
    missing = sum(target not in dag for target in puzzle.targets)
    return (missing, len(dag.values) + _pressure(dag, puzzle.registers), _live_width(dag))


def _better(dag: Dag, other: Dag, puzzle: Puzzle) -> bool:
    return _order(dag, puzzle) < _order(other, puzzle)


def _prebuild(puzzle: Puzzle, sketch: Sketch) -> Dag:
    dag = Dag.from_seeds(puzzle.starting_values)
    # Only numbers used by more than one target. A one-off factor is left to the search.
    for number in sorted(shared_numbers(puzzle)):
        if number in dag or number > puzzle.value_limit:
            continue
        later = [target for target in puzzle.targets if target != number]
        plans = candidate_plans(set(dag.values), number, puzzle.value_limit, sketch.route, later)
        if not plans:
            continue
        cap = 8 if number <= 100 else max(12, number.bit_length() + 3)
        if len(plans[0]) <= cap:
            apply_plan(dag, plans[0], puzzle.value_limit)
    return dag


def _finish(dag: Dag, puzzle: Puzzle, route: str) -> Dag:
    missing = [target for target in puzzle.targets if target not in dag]
    for target in missing:
        if target in dag:
            continue
        later = [other for other in missing if other != target and other not in dag]
        cover_target(dag, target, puzzle.value_limit, route, later)
    return dag


def beam_search(
    puzzle: Puzzle,
    sketch: Sketch,
    width: int = 4,
    rng: random.Random | None = None,
    mode: str = "greedy",
) -> Dag:
    rng = rng or random.Random(0)
    states = [_prebuild(puzzle, sketch)]
    if mode == "greedy":
        guard = 0
        while True:
            incomplete = [dag for dag in states if any(target not in dag for target in puzzle.targets)]
            if not incomplete:
                break
            nxt: list[Dag] = [dag for dag in states if dag not in incomplete]
            for dag in incomplete:
                missing = [target for target in puzzle.targets if target not in dag]
                ranked = sorted(
                    missing,
                    key=lambda target: (_estimate(target, dag.values, puzzle.value_limit), target),
                )
                extended = False
                for target in ranked[:3]:
                    later = [other for other in missing if other != target]
                    plans = candidate_plans(set(dag.values), target, puzzle.value_limit, sketch.route, later)
                    for plan in plans[:3]:
                        child = dag.copy()
                        apply_plan(child, plan, puzzle.value_limit)
                        nxt.append(child)
                        extended = True
                if not extended:
                    nxt.append(dag)
            states = _keep(nxt, width, puzzle)
            guard += 1
            if guard > len(puzzle.targets) + 3:
                break
    else:
        for target in _fixed_order(puzzle, sketch, mode, rng):
            nxt = []
            later = [other for other in puzzle.targets if other != target and other not in puzzle.seed_set]
            for dag in states:
                if target in dag:
                    nxt.append(dag)
                    continue
                plans = candidate_plans(set(dag.values), target, puzzle.value_limit, sketch.route, later)
                if not plans:
                    nxt.append(dag)
                    continue
                for plan in plans[:3]:
                    child = dag.copy()
                    apply_plan(child, plan, puzzle.value_limit)
                    nxt.append(child)
            states = _keep(nxt, width, puzzle) or states
    best = min(states, key=lambda dag: _order(dag, puzzle))
    return _finish(best, puzzle, sketch.route)
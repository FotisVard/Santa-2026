"""Shorten a finished recipe. ruin deletes one helper. recombine mixes several recipes."""

from __future__ import annotations

import heapq
import random
from collections import Counter, defaultdict

from elf.construct.exact import cover_target
from elf.model import Dag, Puzzle
from elf.schedule.allocate import placed_length


def _shortest(puzzle: Puzzle, dags: list[Dag]) -> Dag:
    complete = [dag for dag in dags if all(target in dag for target in puzzle.targets)]
    if not complete:
        return baseline_dag(puzzle)
    return min(complete, key=lambda dag: len(dag.values))


def _recipes(dags: list[Dag]) -> dict[int, list[tuple[str, int, int]]]:
    recipes: dict[int, list[tuple[str, int, int]]] = {}
    seen: set[tuple] = set()
    for dag in dags:
        for index, recipe in enumerate(dag.recipe):
            if recipe is None:
                continue
            op, left, right = recipe
            value = dag.values[index]
            key = (value, op, dag.values[left], dag.values[right])
            if key in seen:
                continue
            seen.add(key)
            recipes.setdefault(value, []).append((op, dag.values[left], dag.values[right]))
    return recipes


def _program_length(puzzle: Puzzle, dag: Dag) -> int | None:
    return placed_length(puzzle, dag)


def _backward(puzzle: Puzzle, recipes: dict[int, list[tuple[str, int, int]]]) -> set[int]:
    seen = set(puzzle.starting_values)
    seen.update(puzzle.targets)
    stack = list(puzzle.targets)
    while stack:
        value = stack.pop()
        for _op, left, right in recipes.get(value, []):
            for side in (left, right):
                if side not in seen:
                    seen.add(side)
                    stack.append(side)
    return seen


def _focus_recipes(
    puzzle: Puzzle, dags: list[Dag]
) -> dict[int, list[tuple[str, int, int]]]:
    """Keep ancestors of the targets. Past 400 values, keep what at least two searches found."""
    recipes = _recipes(dags)
    useful = _backward(puzzle, recipes)
    if len(useful) > 400:
        frequency: Counter[int] = Counter()
        for dag in dags:
            for value in set(dag.values):
                frequency[value] += 1
        useful = set(puzzle.starting_values) | set(puzzle.targets)
        useful.update(value for value, times in frequency.items() if times >= 2)
        shrunk: dict[int, list[tuple[str, int, int]]] = {}
        for value, options in recipes.items():
            if value not in useful:
                continue
            kept = [option for option in options if option[1] in useful and option[2] in useful]
            if kept:
                shrunk[value] = kept
        return shrunk
    return {value: options for value, options in recipes.items() if value in useful}


def _merge(puzzle: Puzzle, dags: list[Dag]) -> Dag | None:
    """Shortest-path mix: each target may come from a different search, and shared steps are kept once."""
    recipes = _focus_recipes(puzzle, dags)
    seeds = list(puzzle.starting_values)
    items: list[tuple[int, str, int, int]] = []
    dependents: dict[int, list[int]] = defaultdict(list)
    for value, options in recipes.items():
        if value in puzzle.seed_set:
            continue
        for op, left, right in options:
            items.append((value, op, left, right))
            index = len(items) - 1
            dependents[left].append(index)
            if right != left:
                dependents[right].append(index)
    cost = {seed: 0 for seed in seeds}
    choice: dict[int, tuple[str, int, int]] = {}
    finalized: set[int] = set()
    queue = [(0, seed) for seed in seeds]
    while queue:
        current, value = heapq.heappop(queue)
        if value in finalized or current != cost.get(value):
            continue
        finalized.add(value)
        for index in dependents.get(value, []):
            output, op, left, right = items[index]
            if left not in finalized or right not in finalized:
                continue
            new_cost = cost[left] + cost[right] + 1
            if new_cost < cost.get(output, 10**18):
                cost[output] = new_cost
                choice[output] = (op, left, right)
                heapq.heappush(queue, (new_cost, output))
    if any(target not in cost for target in puzzle.targets):
        return None
    needed: set[int] = set()
    stack = [target for target in puzzle.targets if target not in puzzle.seed_set]
    while stack:
        value = stack.pop()
        if value in needed or value not in choice:
            continue
        needed.add(value)
        _op, left, right = choice[value]
        stack.append(left)
        stack.append(right)
    return _from_choice(puzzle, {value: choice[value] for value in needed})


def _from_choice(puzzle: Puzzle, choice: dict[int, tuple[str, int, int]]) -> Dag | None:
    dag = Dag.from_seeds(puzzle.starting_values)
    pending = dict(choice)
    guard = 0
    while pending and guard <= len(choice) + 2:
        guard += 1
        progressed = False
        for value, (op, left, right) in list(pending.items()):
            if value in dag:
                pending.pop(value)
                progressed = True
                continue
            if left in dag and right in dag:
                dag.add(value, op, dag.index_of(left), dag.index_of(right))
                pending.pop(value)
                progressed = True
        if not progressed:
            return None
    if pending or any(target not in dag for target in puzzle.targets):
        return None
    return dag


def _cpsat(puzzle: Puzzle, dags: list[Dag]) -> Dag | None:
    try:
        from ortools.sat.python import cp_model
    except ImportError:
        return None

    recipes = _focus_recipes(puzzle, dags)
    values = set(puzzle.starting_values)
    values.update(recipes)
    for options in recipes.values():
        for _op, left, right in options:
            values.add(left)
            values.add(right)
    if len(values) > 400:
        return None

    model = cp_model.CpModel()
    use_value = {value: model.NewBoolVar(f"v{value}") for value in values}
    use_recipe = {}
    for value, options in recipes.items():
        for index, (op, left, right) in enumerate(options):
            use_recipe[(value, index)] = model.NewBoolVar(f"r{value}_{index}")

    for seed in puzzle.starting_values:
        model.Add(use_value[seed] == 1)
    for target in puzzle.targets:
        if target not in use_value:
            return None
        model.Add(use_value[target] == 1)

    level = {value: model.NewIntVar(0, len(values), f"l{value}") for value in values}
    for seed in puzzle.starting_values:
        model.Add(level[seed] == 0)

    for value, options in recipes.items():
        switches = [use_recipe[(value, index)] for index in range(len(options))]
        model.Add(sum(switches) == use_value[value])
        for index, (op, left, right) in enumerate(options):
            chosen = use_recipe[(value, index)]
            model.Add(use_value[left] >= chosen)
            model.Add(use_value[right] >= chosen)
            model.Add(level[value] >= level[left] + 1).OnlyEnforceIf(chosen)
            model.Add(level[value] >= level[right] + 1).OnlyEnforceIf(chosen)
            del op

    for value in values:
        if value not in recipes and value not in puzzle.seed_set:
            model.Add(use_value[value] == 0)

    model.Minimize(sum(use_value[value] for value in values if value not in puzzle.seed_set))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 1.0
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None

    choice: dict[int, tuple[str, int, int]] = {}
    for value, options in recipes.items():
        if solver.Value(use_value[value]) == 0:
            continue
        if value in puzzle.seed_set and all(solver.Value(use_recipe[(value, index)]) == 0 for index in range(len(options))):
            continue
        for index, recipe in enumerate(options):
            if solver.Value(use_recipe[(value, index)]) == 1:
                choice[value] = recipe
                break
    return _from_choice(puzzle, choice)


def recombine(puzzle: Puzzle, dags: list[Dag]) -> Dag:
    candidates = [_shortest(puzzle, dags)]
    merged = _merge(puzzle, dags)
    if merged is not None:
        candidates.append(merged)
    mixed = _cpsat(puzzle, dags)
    if mixed is not None:
        candidates.append(mixed)

    def cost(dag: Dag) -> tuple[int, int]:
        length = _program_length(puzzle, dag)
        if length is None:
            return (10**9, len(dag.values))
        return (length, len(dag.values))

    return min(candidates, key=cost)


def _children(dag: Dag) -> list[list[int]]:
    children: list[list[int]] = [[] for _ in dag.values]
    for index, recipe in enumerate(dag.recipe):
        if recipe is None:
            continue
        _op, left, right = recipe
        children[left].append(index)
        children[right].append(index)
    return children


def _descendants(children: list[list[int]], root: int) -> set[int]:
    seen: set[int] = set()
    stack = [root]
    while stack:
        node = stack.pop()
        for child in children[node]:
            if child not in seen:
                seen.add(child)
                stack.append(child)
    return seen


def _without(dag: Dag, drop: set[int]) -> Dag:
    """Copy the recipe without the dropped numbers. A step whose inputs were dropped is dropped too."""
    kept = Dag.from_seeds(dag.values[: dag.n_seeds])
    for index, recipe in enumerate(dag.recipe):
        if index < dag.n_seeds or recipe is None or index in drop:
            continue
        op, left, right = recipe
        left_value = dag.values[left]
        right_value = dag.values[right]
        if left_value not in kept or right_value not in kept:
            continue
        kept.add(dag.values[index], op, kept.index_of(left_value), kept.index_of(right_value))
    return kept


def ruin(puzzle: Puzzle, dag: Dag, rng: random.Random, route: str, attempts: int = 4) -> Dag:
    """Delete a helper and rebuild what depended on it. Keep the cut only when the placed program is shorter."""
    target_set = set(puzzle.targets)
    helpers = [
        index
        for index, recipe in enumerate(dag.recipe)
        if recipe is not None and dag.values[index] not in target_set
    ]
    if not helpers:
        return dag
    children = _children(dag)
    ranked = sorted(helpers, key=lambda index: len(_descendants(children, index)), reverse=True)
    choices = ranked[:4]
    rng.shuffle(choices)
    cuts: list[set[int]] = []
    for helper in choices:
        cuts.append(_descendants(children, helper) | {helper})
    if len(choices) >= 2:
        first = _descendants(children, choices[0]) | {choices[0]}
        second = _descendants(children, choices[1]) | {choices[1]}
        cuts.append(first | second)
    best = dag
    best_length = placed_length(puzzle, dag)
    for drop in cuts[:attempts]:
        rebuilt = _without(dag, drop)
        try:
            missing = [target for target in puzzle.targets if target not in rebuilt]
            for target in missing:
                if target in rebuilt:
                    continue
                later = [other for other in missing if other != target and other not in rebuilt]
                cover_target(rebuilt, target, puzzle.value_limit, route, later)
        except (ValueError, KeyError):
            continue
        if any(target not in rebuilt for target in puzzle.targets):
            continue
        rebuilt_length = placed_length(puzzle, rebuilt)
        if rebuilt_length is None:
            continue
        if best_length is None or rebuilt_length < best_length:
            best = rebuilt
            best_length = rebuilt_length
    return best


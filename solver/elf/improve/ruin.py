"""Delete a helper and rebuild what depended on it. Keep the cut only when the program gets shorter."""

from __future__ import annotations

import random

from elf.construct.exact import cover_target
from elf.metrics import headroom
from elf.model import Dag, Program, Puzzle
from elf.schedule.allocate import AllocationError, allocate
from elf.structure.route import route_name
from elf.verify import verify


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


def _length(puzzle: Puzzle, dag: Dag) -> int | None:
    try:
        steps = allocate(dag, puzzle.registers)
    except AllocationError:
        return None
    report = verify(puzzle, Program(puzzle.id, steps))
    if not report.ok:
        return None
    return report.length


def ruin(puzzle: Puzzle, dag: Dag, rng: random.Random, attempts: int = 4) -> Dag:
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
    route = route_name(puzzle, headroom(puzzle))
    best = dag
    best_length = _length(puzzle, dag)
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
        rebuilt_length = _length(puzzle, rebuilt)
        if rebuilt_length is None:
            continue
        if best_length is None or rebuilt_length < best_length:
            best = rebuilt
            best_length = rebuilt_length
    return best
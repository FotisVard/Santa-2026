"""The backup recipe: make 1, then double-and-add every missing target."""

from __future__ import annotations

from elf.construct.backward import plan_binary
from elf.construct.exact import apply_plan
from elf.model import Dag, Puzzle


def baseline_dag(puzzle: Puzzle) -> Dag:
    dag = Dag.from_seeds(puzzle.starting_values)
    missing = sorted(set(puzzle.targets) - set(dag.values))
    for target in missing:
        if target in dag:
            continue
        plan = plan_binary(set(dag.values), target, puzzle.value_limit)
        if plan is None:
            raise ValueError(f"{puzzle.id}: binary method cannot build {target}")
        apply_plan(dag, plan, puzzle.value_limit)
    return dag
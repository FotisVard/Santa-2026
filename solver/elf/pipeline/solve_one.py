"""One puzzle: understand it, search, mix the searches, then check the rules."""

from __future__ import annotations

import random
import time

from elf.construct.backward import baseline_dag
from elf.construct.beam import beam_search
from elf.construct.closure import dag_from_exhaustive
from elf.improve.recombine import recombine, ruin
from elf.model import Dag, Puzzle, SolveResult
from elf.schedule.allocate import AllocationError, place
from elf.structure.route import build_sketch
from elf.verify import verify

_MODES = ("greedy", "smooth", "cluster", "sorted", "reverse", "shuffle")


def realize(puzzle: Puzzle, dag: Dag):
    """Place a recipe into registers. Raises if it will not fit or the checker rejects it."""
    return place(puzzle, dag)


def _realize(puzzle: Puzzle, dag: Dag):
    try:
        program = place(puzzle, dag)
    except (AllocationError, ValueError):
        return None
    return program, len(program)


def solve_one(
    puzzle: Puzzle,
    restarts: int = 3,
    beam_width: int = 4,
    seed: int = 0,
    use_ruin: bool = True,
    use_recombine: bool = True,
    budget_seconds: float | None = None,
) -> SolveResult:
    sketch = build_sketch(puzzle)
    deadline = None if budget_seconds is None else time.perf_counter() + budget_seconds
    dags: list[Dag] = []
    for restart in range(max(1, restarts)):
        if deadline is not None and dags and time.perf_counter() >= deadline:
            break
        mode = _MODES[restart % len(_MODES)]
        rng = random.Random(seed + restart * 17)
        dag = beam_search(puzzle, sketch, width=beam_width, rng=rng, mode=mode)
        if use_ruin and (deadline is None or time.perf_counter() < deadline):
            dag = ruin(puzzle, dag, rng, sketch.route)
        dags.append(dag)
    if sketch.route == "tiny" or puzzle.value_limit <= 300:
        if deadline is None or time.perf_counter() < deadline:
            small = dag_from_exhaustive(puzzle)
            if small is not None:
                dags.append(small)
    chosen = recombine(puzzle, dags) if use_recombine and dags else None
    pool: list[Dag] = []
    if chosen is not None:
        pool.append(chosen)
    pool.extend(dags)
    pool.append(baseline_dag(puzzle))

    best_program = None
    best_length = None
    best_dag_cost = None
    for dag in pool:
        realized = _realize(puzzle, dag)
        if realized is None:
            continue
        program, length = realized
        if best_length is None or length < best_length:
            best_program = program
            best_length = length
            best_dag_cost = len(dag.values) - dag.n_seeds
    if best_program is None or best_length is None or best_dag_cost is None:
        raise RuntimeError(f"{puzzle.id}: every recipe failed the checker")
    report = verify(puzzle, best_program)
    return SolveResult(best_program, report, sketch, best_dag_cost)
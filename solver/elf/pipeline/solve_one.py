"""Solve one puzzle: build shared powers and small products, then each target."""

from __future__ import annotations

import time

from elf.construct.exact import cover_target
from elf.model import Dag, Instruction, Program, Puzzle
from elf.verify import verify


def _last_use(steps: list[tuple[int, str, int, int]]) -> dict[int, int]:
    last: dict[int, int] = {}
    for index, (_value, _op, left, right) in enumerate(steps):
        last[left] = index
        last[right] = index
    return last


def _place(puzzle: Puzzle, dag: Dag) -> Program:
    steps = list(dag.recipe)
    last = _last_use(steps)
    registers: list[int | None] = [None] * puzzle.registers
    where: dict[int, int] = {}
    for index, value in enumerate(puzzle.starting_values):
        registers[index] = value
        where[value] = index

    program = Program(puzzle.id, [])
    for index, (value, op, left, right) in enumerate(steps):
        left_reg = where.get(left)
        right_reg = where.get(right)
        if left_reg is None or right_reg is None:
            raise RuntimeError(f"{puzzle.id}: {value} needs {left} and {right}, and one is gone")
        dest = None
        for reg, current in enumerate(registers):
            if current is None:
                dest = reg
                break
            if last.get(current, -1) < index and current not in (left, right):
                dest = reg
                break
            if current == left and last.get(left, -1) == index and reg == left_reg:
                dest = reg
                break
            if current == right and last.get(right, -1) == index and reg == right_reg:
                dest = reg
                break
        if dest is None:
            raise RuntimeError(f"{puzzle.id}: no free register while writing {value}")
        old = registers[dest]
        if old is not None and where.get(old) == dest:
            del where[old]
        registers[dest] = value
        where[value] = dest
        program.instructions.append(Instruction(op, left_reg, right_reg, dest))
    return program


def _spine(targets: tuple[int, ...], limit: int) -> list[int]:
    primes = (2, 3, 5, 7)
    need = {prime: 0 for prime in primes}
    for value in targets:
        rest = value
        for prime in primes:
            count = 0
            while rest % prime == 0:
                rest //= prime
                count += 1
            if count > need[prime]:
                need[prime] = count
    powers: list[int] = []
    for prime, count in need.items():
        power = prime
        for _ in range(count):
            if power > limit:
                break
            powers.append(power)
            if power > limit // prime:
                break
            power *= prime
    return powers


def solve_one(
    puzzle: Puzzle,
    restarts: int = 1,
    beam_width: int = 1,
    seed: int = 0,
    use_ruin: bool = False,
    use_recombine: bool = False,
    budget_seconds: float | None = None,
) -> Program:
    del restarts, beam_width, seed, use_ruin, use_recombine
    deadline = None if budget_seconds is None else time.perf_counter() + budget_seconds
    dag = Dag(puzzle.starting_values, [])

    for power in _spine(puzzle.new_targets, puzzle.value_limit):
        if deadline is not None and time.perf_counter() >= deadline:
            break
        if power not in dag:
            dag = cover_target(dag, power, puzzle.value_limit)

    # Small products that actually divide a remaining target.
    small = (2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 16, 18, 20, 24, 25, 27, 32)
    for s in small:
        if deadline is not None and time.perf_counter() >= deadline:
            break
        if s not in dag and s <= puzzle.value_limit and any(t % s == 0 for t in puzzle.new_targets):
            try:
                dag = cover_target(dag, s, puzzle.value_limit)
            except ValueError:
                pass

    remaining = list(puzzle.new_targets)

    def _order(value: int) -> tuple[int, int]:
        divides = sum(1 for other in remaining if other != value and other % value == 0)
        return (-divides, value)

    remaining.sort(key=_order)
    for target in remaining:
        if deadline is not None and time.perf_counter() >= deadline:
            break
        dag = cover_target(dag, target, puzzle.value_limit)

    program = _place(puzzle, dag)
    report = verify(puzzle, program)
    if not report.ok:
        raise RuntimeError(f"{puzzle.id}: checker rejected the program: {report.error}")
    return program
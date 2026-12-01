"""Replay a program under the competition rules. One failure rejects it."""

from __future__ import annotations

from elf.model import OPS, Instruction, Program, Puzzle, Report
from elf.structure.route import headroom

MAX_INSTRUCTIONS = 4096
MAX_CELL_BYTES = 131_072


def verify(puzzle: Puzzle, program: Program | list[Instruction]) -> Report:
    if isinstance(program, Program):
        if program.puzzle_id != puzzle.id:
            return Report(False, len(program), error="puzzle id does not match program")
        steps = program.instructions
    else:
        steps = list(program)

    if len(steps) > MAX_INSTRUCTIONS:
        return Report(
            False,
            len(steps),
            error=f"more than {MAX_INSTRUCTIONS} instructions",
        )

    registers: list[int | None] = [None] * puzzle.registers
    for index, value in enumerate(puzzle.starting_values):
        registers[index] = value

    wanted = set(puzzle.targets)
    covered = {value for value in puzzle.starting_values if value in wanted}

    for step_number, step in enumerate(steps, start=1):
        if step.op not in OPS:
            return Report(False, len(steps), error=f"step {step_number}: bad operator {step.op}")
        for name, reg in (("i", step.i), ("j", step.j), ("d", step.d)):
            if not 0 <= reg < puzzle.registers:
                return Report(
                    False,
                    len(steps),
                    error=f"step {step_number}: register {name}={reg} out of range",
                )
        left = registers[step.i]
        right = registers[step.j]
        if left is None or right is None:
            return Report(
                False,
                len(steps),
                error=f"step {step_number}: read an empty register",
            )
        if step.op == "+":
            result = left + right
        elif step.op == "-":
            if left <= right:
                return Report(
                    False,
                    len(steps),
                    error=f"step {step_number}: subtraction {left}-{right} is not positive",
                )
            result = left - right
        elif step.op == "*":
            result = left * right
        else:
            if right == 0 or left % right != 0:
                return Report(
                    False,
                    len(steps),
                    error=f"step {step_number}: division {left}/{right} is not exact",
                )
            result = left // right
        if result <= 0 or result > puzzle.value_limit:
            return Report(
                False,
                len(steps),
                error=f"step {step_number}: result {result} outside 1..{puzzle.value_limit}",
            )
        registers[step.d] = result
        if result in wanted:
            covered.add(result)

    missing = tuple(sorted(wanted - covered))
    if missing:
        return Report(False, len(steps), missing, error=f"missing {missing[:8]}")
    return Report(True, len(steps))

def summarize(puzzle: Puzzle, program: Program) -> dict[str, object]:
    """One line of score: length, floor, and how far above the floor."""
    report = verify(puzzle, program)
    floor = puzzle.floor
    length = report.length
    return {
        "id": puzzle.id,
        "ok": report.ok,
        "length": length,
        "floor": floor,
        "ratio": (length / floor) if floor else 0.0,
        "helpers": max(0, length - floor),
        "headroom": headroom(puzzle),
        "error": report.error,
    }
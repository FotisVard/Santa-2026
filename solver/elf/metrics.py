"""How long a program is, and how far above the floor."""

from __future__ import annotations

from elf.model import Program, Puzzle
from elf.verify import verify


def headroom(puzzle: Puzzle) -> float:
    largest = max(puzzle.targets) if puzzle.targets else 1
    return puzzle.value_limit / largest


def summarize(puzzle: Puzzle, program: Program) -> dict:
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
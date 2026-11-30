"""Solve two built-in puzzles so the pipeline can be run with no Kaggle download."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from elf.model import Puzzle
from elf.pipeline.solve_one import solve_one


def show(puzzle: Puzzle) -> None:
    result = solve_one(puzzle, restarts=3, beam_width=4, seed=1)
    print(f"\n{puzzle.id}  route {result.sketch.route}  atoms {result.sketch.atoms}")
    print(f"targets {list(puzzle.targets)}  ceiling {puzzle.value_limit}")
    print(f"instructions {result.report.length}  floor {puzzle.floor}  ok {result.report.ok}")
    for step in result.program.instructions:
        print(f"  {step.as_list()}")


def main() -> None:
    show(Puzzle("example_0001", (3,), (1, 2, 5, 8), 9, 48))
    show(Puzzle("share_0001", (3,), (21, 24, 45), 1000, 48))


if __name__ == "__main__":
    main()
"""Run the solver on every puzzle in a CSV and write the submission."""

from __future__ import annotations

import time
from pathlib import Path

from elf.io_csv import load_puzzles, write_submission
from elf.pipeline.solve_one import solve_one
from elf.verify import summarize


def puzzles_or_die(path: str) -> None:
    if not Path(path).exists():
        raise SystemExit(f"missing {path}")


def run_all(
    puzzles_path: str,
    out_path: str,
    runs_path: str,
    restarts: int,
    beam_width: int,
    limit: int | None,
    workers: int,
    budget: float | None,
) -> None:
    puzzles = load_puzzles(puzzles_path)
    if limit is not None:
        puzzles = puzzles[:limit]
    rows = []
    total_length = 0
    total_floor = 0
    for puzzle in puzzles:
        started = time.perf_counter()
        print(f"solving {puzzle.id} ...", flush=True)
        try:
            program = solve_one(
                puzzle,
                restarts=restarts,
                beam_width=beam_width,
                budget_seconds=budget,
            )
            report = summarize(puzzle, program)
            elapsed = time.perf_counter() - started
            length = len(program)
            floor = puzzle.floor
            total_length += length
            total_floor += floor
            print(
                f"{puzzle.id}  length={length}  floor={floor}  "
                f"ratio={report.get('ratio', 0):.2f}  {elapsed:.1f}s",
                flush=True,
            )
            rows.append({"id": puzzle.id, "program": program, "length": length, "floor": floor})
        except Exception as exc:
            print(f"{puzzle.id}  FAILED  {exc}", flush=True)
    write_submission(out_path, rows)
    print(f"total instructions = {total_length}   total floor = {total_floor}   puzzles = {len(rows)}")
    print(f"wrote {out_path}")
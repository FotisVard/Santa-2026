"""Solve every puzzle in a file and write submission.csv."""

from __future__ import annotations

from pathlib import Path

from elf.io_csv import load_puzzles, write_submission
from elf.metrics import summarize
from elf.model import Puzzle
from elf.pipeline.portfolio import load_saved, remember
from elf.pipeline.solve_one import solve_one


def run_all(
    puzzles_path: str | Path,
    out_path: str | Path,
    runs_dir: str | Path = "runs",
    restarts: int = 3,
    beam_width: int = 4,
    limit: int | None = None,
) -> list[dict]:
    puzzles = load_puzzles(puzzles_path)
    if limit is not None:
        puzzles = puzzles[:limit]
    store = Path(runs_dir)
    rows = []
    programs = []
    for puzzle in puzzles:
        result = solve_one(puzzle, restarts=restarts, beam_width=beam_width)
        remember(store, puzzle, result.program)
        saved = load_saved(store, puzzle.id)
        assert saved is not None
        programs.append(saved)
        row = summarize(puzzle, saved)
        row["route"] = result.sketch.route
        rows.append(row)
        print(
            f"{row['id']}  {row['length']} instr  "
            f"floor {row['floor']}  ratio {row['ratio']:.2f}  route {row['route']}"
        )
    write_submission(programs, out_path)
    total = sum(row["length"] for row in rows)
    print(f"puzzles {len(rows)}  total {total}  wrote {out_path}")
    return rows


def puzzles_or_die(path: str | Path) -> list[Puzzle]:
    source = Path(path)
    if not source.exists():
        raise SystemExit(
            f"Missing {source}. Download puzzles.csv from the Kaggle data tab into solver/data/."
        )
    return load_puzzles(source)
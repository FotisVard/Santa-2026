"""Solve every puzzle in a file, remember the shortest legal program, and write submission.csv."""

from __future__ import annotations

import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from elf.io_csv import load_puzzles, write_submission
from elf.model import Instruction, Program, Puzzle
from elf.pipeline.solve_one import solve_one
from elf.verify import summarize, verify


def _solve_job(spec: tuple) -> dict:
    puzzle, restarts, beam_width, budget, seed = spec
    started = time.perf_counter()
    result = solve_one(
        puzzle,
        restarts=restarts,
        beam_width=beam_width,
        seed=seed,
        budget_seconds=budget,
    )
    return {
        "id": puzzle.id,
        "instructions": result.program.as_jsonable(),
        "route": result.sketch.route,
        "seconds": time.perf_counter() - started,
    }


def run_all(
    puzzles_path: str | Path,
    out_path: str | Path,
    runs_dir: str | Path = "runs",
    restarts: int = 3,
    beam_width: int = 4,
    limit: int | None = None,
    workers: int = 1,
    budget_seconds: float | None = None,
) -> list[dict]:
    puzzles = load_puzzles(puzzles_path)
    if limit is not None:
        puzzles = puzzles[:limit]
    store = Path(runs_dir)
    jobs = [
        (puzzle, restarts, beam_width, budget_seconds, index)
        for index, puzzle in enumerate(puzzles)
    ]
    by_id = {puzzle.id: puzzle for puzzle in puzzles}
    if workers <= 1:
        solved = [_solve_job(job) for job in jobs]
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            solved = list(pool.map(_solve_job, jobs))

    rows = []
    programs = []
    for item in solved:
        puzzle = by_id[item["id"]]
        program = Program(item["id"], [Instruction.from_list(step) for step in item["instructions"]])
        remember(store, puzzle, program)
        saved = load_saved(store, puzzle.id)
        assert saved is not None
        programs.append(saved)
        row = summarize(puzzle, saved)
        row["route"] = item["route"]
        row["seconds"] = item["seconds"]
        rows.append(row)
        print(
            f"{row['id']}  {row['length']} instr  "
            f"floor {row['floor']}  ratio {row['ratio']:.2f}  "
            f"route {row['route']}  {row['seconds']:.1f}s"
        )
    write_submission(programs, out_path)
    total = sum(row["length"] for row in rows)
    elapsed = sum(row["seconds"] for row in rows)
    print(f"puzzles {len(rows)}  total {total}  cpu {elapsed:.1f}s  wrote {out_path}")
    return rows


def puzzles_or_die(path: str | Path) -> list[Puzzle]:
    source = Path(path)
    if not source.exists():
        raise SystemExit(
            f"Missing {source}. Download puzzles.csv from the Kaggle data tab into solver/data/."
        )
    return load_puzzles(source)


def _saved_path(runs_dir: Path, puzzle_id: str) -> Path:
    return runs_dir / f"{puzzle_id.replace('/', '_')}.json"


def load_saved(runs_dir: Path, puzzle_id: str) -> Program | None:
    """The program stored from an earlier run, or None."""
    path = _saved_path(runs_dir, puzzle_id)
    if not path.exists():
        return None
    raw = json.loads(path.read_text(encoding="utf-8"))
    steps = [Instruction.from_list(item) for item in raw["instructions"]]
    return Program(raw["id"], steps)


def remember(runs_dir: Path, puzzle: Puzzle, program: Program) -> bool:
    """Save the program when it is legal and shorter than what is already stored."""
    report = verify(puzzle, program)
    if not report.ok:
        return False
    runs_dir.mkdir(parents=True, exist_ok=True)
    previous = load_saved(runs_dir, puzzle.id)
    if previous is not None and len(previous) <= len(program):
        return False
    payload = {
        "id": puzzle.id,
        "length": len(program),
        "instructions": program.as_jsonable(),
    }
    _saved_path(runs_dir, puzzle.id).write_text(json.dumps(payload), encoding="utf-8")
    return True
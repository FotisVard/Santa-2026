"""Remember the shortest legal program we have found for each puzzle."""

from __future__ import annotations

import json
from pathlib import Path

from elf.model import Instruction, Program, Puzzle
from elf.verify import verify


def _path(runs_dir: Path, puzzle_id: str) -> Path:
    safe = puzzle_id.replace("/", "_")
    return runs_dir / f"{safe}.json"


def load_saved(runs_dir: Path, puzzle_id: str) -> Program | None:
    path = _path(runs_dir, puzzle_id)
    if not path.exists():
        return None
    raw = json.loads(path.read_text(encoding="utf-8"))
    steps = [Instruction.from_list(item) for item in raw["instructions"]]
    return Program(raw["id"], steps)


def remember(runs_dir: Path, puzzle: Puzzle, program: Program) -> bool:
    """Save the program when it is legal and shorter than what we already stored."""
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
    _path(runs_dir, puzzle.id).write_text(json.dumps(payload), encoding="utf-8")
    return True
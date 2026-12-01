"""Read puzzle files and write a submission CSV."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from elf.model import Instruction, Program, Puzzle
from elf.verify import MAX_CELL_BYTES


def _parse_json_list(cell: str | list) -> list:
    if isinstance(cell, list):
        return cell
    return json.loads(cell)


def _optional_int(row: dict, key: str) -> int | None:
    raw = row.get(key)
    if raw is None or raw == "":
        return None
    return int(raw)


def load_puzzles(path: str | Path) -> list[Puzzle]:
    puzzles: list[Puzzle] = []
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            puzzles.append(
                Puzzle(
                    id=row["id"],
                    starting_values=tuple(int(v) for v in _parse_json_list(row["starting_values"])),
                    targets=tuple(int(v) for v in _parse_json_list(row["targets"])),
                    value_limit=int(row["value_limit"]),
                    registers=int(row.get("registers") or 48),
                    family=row.get("family") or None,
                    design_tier=row.get("design_tier") or None,
                    lower_bound=_optional_int(row, "lower_bound"),
                )
            )
    return puzzles


def program_json(program: Program) -> str:
    payload = program.as_jsonable()
    text = json.dumps(payload, separators=(",", ":"))
    size = len(text.encode("utf-8"))
    if size > MAX_CELL_BYTES:
        raise ValueError(f"{program.puzzle_id}: program cell is {size} bytes, limit is {MAX_CELL_BYTES}")
    return text


def write_submission(programs: list[Program], path: str | Path) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(programs, key=lambda program: program.puzzle_id)
    with destination.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["id", "program"])
        for program in ordered:
            writer.writerow([program.puzzle_id, program_json(program)])


def load_submission(path: str | Path) -> dict[str, Program]:
    found: dict[str, Program] = {}
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            raw = json.loads(row["program"])
            steps = [Instruction.from_list(item) for item in raw]
            found[row["id"]] = Program(row["id"], steps)
    return found
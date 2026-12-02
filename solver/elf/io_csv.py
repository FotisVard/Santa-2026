"""Load puzzles from a CSV and write a submission CSV."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from elf.model import Instruction, Program, Puzzle


def load_puzzles(path: str) -> list[Puzzle]:
    puzzles = []
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            starting = tuple(int(x) for x in json.loads(row["starting_values"]))
            targets = tuple(int(x) for x in json.loads(row["targets"]))
            puzzles.append(
                Puzzle(
                    id=row["id"],
                    starting_values=starting,
                    targets=targets,
                    value_limit=int(row["value_limit"]),
                    registers=int(row.get("registers", 48)),
                    family=row.get("family"),
                    design_tier=row.get("design_tier"),
                    lower_bound=int(row["lower_bound"]) if row.get("lower_bound") else None,
                )
            )
    return puzzles


def write_submission(path: str, rows: list[dict]) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["id", "program"])
        for row in rows:
            program = row["program"]
            instructions = [[step.op, step.i, step.j, step.d] for step in program.instructions]
            writer.writerow([row["id"], json.dumps(instructions)])
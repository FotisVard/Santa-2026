"""Decide how a puzzle should be searched."""

from __future__ import annotations

from elf.metrics import headroom
from elf.model import Puzzle, Sketch
from elf.structure.atoms import find_atoms
from elf.structure.features import cluster_targets, gcd_all


def route_name(puzzle: Puzzle, room: float) -> str:
    largest = max(puzzle.targets) if puzzle.targets else 1
    # True tiny puzzles fit in a handful of values. A low ceiling on a large
    # target is a different problem: multiplication has almost no room.
    if puzzle.value_limit <= 30 and largest <= 30:
        return "tiny"
    if room < 2:
        return "tight"
    return "loose"


def build_sketch(puzzle: Puzzle) -> Sketch:
    room = headroom(puzzle)
    return Sketch(
        headroom=room,
        route=route_name(puzzle, room),
        atoms=find_atoms(puzzle),
        clusters=cluster_targets(puzzle),
        gcd_all=gcd_all(puzzle),
    )
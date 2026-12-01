"""Facts about a puzzle, then the search route. No recipes and no registers."""

from __future__ import annotations

import math

from elf.model import Puzzle, Sketch
from elf.structure.atoms import find_atoms


def headroom(puzzle: Puzzle) -> float:
    """How many times the ceiling is larger than the biggest target. Under 2 is tight."""
    largest = max(puzzle.targets) if puzzle.targets else 1
    if largest <= 0:
        raise ValueError("targets must be positive")
    return puzzle.value_limit / largest


def gcd_all(puzzle: Puzzle) -> int:
    value = 0
    for target in puzzle.targets:
        value = math.gcd(value, target)
    return value


def cluster_targets(puzzle: Puzzle) -> tuple[tuple[int, ...], ...]:
    """Group nearby targets. A later step can build the first and then the gaps."""
    ordered = sorted(set(puzzle.targets))
    if not ordered:
        return ()
    groups: list[list[int]] = [[ordered[0]]]
    for target in ordered[1:]:
        previous = groups[-1][-1]
        gap = target - previous
        close = gap <= max(100, previous // 1000)
        if close:
            groups[-1].append(target)
        else:
            groups.append([target])
    return tuple(tuple(group) for group in groups)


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
"""Facts about a puzzle that do not require search: ceiling, gcd, clusters."""

from __future__ import annotations

import math

from elf.metrics import headroom
from elf.model import Puzzle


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


def puzzle_features(puzzle: Puzzle) -> dict:
    return {
        "headroom": headroom(puzzle),
        "gcd_all": gcd_all(puzzle),
        "clusters": cluster_targets(puzzle),
        "floor": puzzle.floor,
        "n_targets": len(puzzle.targets),
        "n_seeds": len(puzzle.starting_values),
    }
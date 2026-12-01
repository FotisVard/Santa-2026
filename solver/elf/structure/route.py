"""Facts about a puzzle, then the search route. No recipes and no registers."""

from __future__ import annotations

import math
from collections import Counter

from elf.model import Puzzle, Sketch

_PRIMES = (2, 3, 5, 7, 11, 13)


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


def _strip_small(value: int) -> int:
    """Remove the primes 2, 3, 5, 7, 11 and 13. What remains is the shared core, if several targets have it."""
    for prime in _PRIMES:
        while value % prime == 0 and value != prime:
            value //= prime
    return value


def find_atoms(puzzle: Puzzle, limit: int = 8) -> tuple[int, ...]:
    """Small numbers that show up often: primes, gaps, and cofactors under 10000."""
    counts: Counter[int] = Counter()
    for target in puzzle.targets:
        value = target
        for prime in _PRIMES:
            while value % prime == 0 and value != prime:
                counts[prime] += 1
                value //= prime
        cofactor = _strip_small(target)
        if 1 < cofactor <= 10_000:
            counts[cofactor] += 3
    ordered = sorted(set(puzzle.targets))
    for left, right in zip(ordered, ordered[1:]):
        gap = right - left
        if 0 < gap <= 100:
            counts[gap] += 2
    ranked = [value for value, _count in counts.most_common() if 1 <= value <= puzzle.value_limit]
    atoms: list[int] = []
    for value in ranked:
        if value not in atoms:
            atoms.append(value)
        if len(atoms) >= limit:
            break
    if 1 not in atoms and 1 <= puzzle.value_limit:
        atoms.insert(0, 1)
        atoms = atoms[:limit]
    return tuple(atoms)


def shared_numbers(puzzle: Puzzle, limit: int = 12) -> tuple[int, ...]:
    """Numbers worth building once because more than one target can use them."""
    targets = sorted(set(puzzle.targets))
    counts: Counter[int] = Counter()
    divisor = 0
    for target in targets:
        divisor = math.gcd(divisor, target)
    if divisor > 1 and len(targets) >= 2:
        counts[divisor] += len(targets)
    cofactor_hits: Counter[int] = Counter()
    for target in targets:
        cofactor = _strip_small(target)
        if 1 < cofactor <= puzzle.value_limit and cofactor != target:
            cofactor_hits[cofactor] += 1
    for cofactor, hits in cofactor_hits.items():
        if hits >= 2:
            counts[cofactor] += 3 * hits
    sample = targets
    if len(sample) > 60:
        sample = targets[:40] + targets[-20:]
    for index, left in enumerate(sample):
        for right in sample[index + 1 : index + 8]:
            common = math.gcd(left, right)
            if common > 1:
                counts[common] += 2
    gaps: Counter[int] = Counter()
    for left, right in zip(targets, targets[1:]):
        gap = right - left
        if gap > 0:
            gaps[gap] += 1
    for gap, times in gaps.items():
        if times >= 2 and gap <= puzzle.value_limit:
            counts[gap] += times
    ranked = []
    for value, times in counts.most_common():
        if times < 2 or value in puzzle.seed_set:
            continue
        if value <= 0 or value > puzzle.value_limit:
            continue
        if value not in ranked:
            ranked.append(value)
        if len(ranked) >= limit:
            break
    return tuple(ranked)
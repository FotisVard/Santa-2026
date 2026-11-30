"""Guess the small numbers, and the larger ones several targets share."""

from __future__ import annotations

import math
from collections import Counter

from elf.model import Puzzle

_PRIMES = (2, 3, 5, 7, 11, 13)


def _strip_small(value: int) -> int:
    for prime in _PRIMES:
        while value % prime == 0 and value != prime:
            value //= prime
    return value


def find_atoms(puzzle: Puzzle, limit: int = 8) -> tuple[int, ...]:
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
    """Numbers worth building once because more than one target can use them.

    Unlike find_atoms, a repeated cofactor is kept even when it is large.
    A cofactor that appears only once, and is itself a target, is not.
    """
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
"""Shared objects. A Dag is the math; a Program is that math placed in registers."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Optional

OPS = ("+", "-", "*", "/")


def compute(op: str, a: int, b: int, limit: int) -> Optional[int]:
    """Return a legal result, or None if this operation is forbidden."""
    if a <= 0 or b <= 0:
        return None
    if op == "+":
        result = a + b
    elif op == "-":
        if a <= b:
            return None
        result = a - b
    elif op == "*":
        if b > limit or a > limit // b:
            return None
        result = a * b
    elif op == "/":
        if a < b or a % b != 0:
            return None
        result = a // b
    else:
        return None
    if result <= 0 or result > limit:
        return None
    return result


@dataclass(frozen=True)
class Puzzle:
    id: str
    starting_values: tuple[int, ...]
    targets: tuple[int, ...]
    value_limit: int
    registers: int = 48
    family: Optional[str] = None
    design_tier: Optional[str] = None
    lower_bound: Optional[int] = None

    def __post_init__(self) -> None:
        if not self.starting_values:
            raise ValueError(f"{self.id}: a puzzle needs at least one starting value")
        if self.registers < len(self.starting_values):
            raise ValueError(f"{self.id}: more starting values than registers")
        if any(v <= 0 or v > self.value_limit for v in self.starting_values):
            raise ValueError(f"{self.id}: starting value outside 1..value_limit")
        if any(t <= 0 or t > self.value_limit for t in self.targets):
            raise ValueError(f"{self.id}: target outside 1..value_limit")

    @property
    def seed_set(self) -> set[int]:
        return set(self.starting_values)

    @property
    def new_targets(self) -> tuple[int, ...]:
        seeds = self.seed_set
        return tuple(t for t in self.targets if t not in seeds)

    @property
    def floor(self) -> int:
        if self.lower_bound is not None:
            return self.lower_bound
        return len(set(self.targets) - self.seed_set)


@dataclass(frozen=True)
class Instruction:
    op: str
    i: int
    j: int
    d: int


@dataclass
class Program:
    puzzle_id: str
    instructions: list[Instruction] = field(default_factory=list)

    def __len__(self) -> int:
        return len(self.instructions)


@dataclass
class Report:
    ok: bool
    length: int
    missing: tuple[int, ...] = ()
    error: str = ""


Plan = list[tuple[int, str, int, int]]


class Dag:
    """The math: a list of steps that produce numbers from the starting values."""

    def __init__(self, starting_values: Iterable[int], recipe: list[tuple[int, str, int, int]] | None = None) -> None:
        self.starting_values = tuple(starting_values)
        self.recipe: list[tuple[int, str, int, int]] = list(recipe or [])
        self._values: set[int] = set(self.starting_values)
        for value, _op, _left, _right in self.recipe:
            self._values.add(value)

    @property
    def values(self) -> set[int]:
        return set(self._values)

    def __contains__(self, value: int) -> bool:
        return value in self._values

    def apply_plan(self, plan: Plan, limit: int) -> None:
        for value, op, left, right in plan:
            if value in self._values:
                continue
            result = compute(op, left, right, limit)
            if result is None or result != value:
                raise ValueError(f"illegal step {value} = {left} {op} {right}")
            self.recipe.append((value, op, left, right))
            self._values.add(value)


@dataclass
class Sketch:
    """A short description of how a puzzle should be searched. Used by route.py."""
    route: str = "loose"
    depth: int = 6
    keep: int = 40
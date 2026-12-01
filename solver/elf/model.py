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
        """One new number per instruction, so this many instructions is the minimum."""
        if self.lower_bound is not None:
            return self.lower_bound
        return len(set(self.targets) - self.seed_set)


@dataclass(frozen=True)
class Instruction:
    op: str
    i: int
    j: int
    d: int

    def as_list(self) -> list:
        return [self.op, self.i, self.j, self.d]

    @classmethod
    def from_list(cls, raw: list) -> "Instruction":
        op, i, j, d = raw
        return cls(str(op), int(i), int(j), int(d))


@dataclass
class Program:
    puzzle_id: str
    instructions: list[Instruction]

    def __len__(self) -> int:
        return len(self.instructions)

    def as_jsonable(self) -> list:
        return [step.as_list() for step in self.instructions]


# A plan step is (new value, op, left value, right value).
Plan = list[tuple[int, str, int, int]]


@dataclass
class Dag:
    """Each number is either a seed or the result of one operation on two earlier numbers."""

    values: list[int]
    recipe: list[Optional[tuple[str, int, int]]]
    _index: dict[int, int] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        if len(self.values) != len(self.recipe):
            raise ValueError("every dag value needs a recipe slot")
        self._index = {}
        for i, value in enumerate(self.values):
            self._index.setdefault(value, i)

    @classmethod
    def from_seeds(cls, seeds: Iterable[int]) -> "Dag":
        values = [int(v) for v in seeds]
        if not values:
            raise ValueError("dag needs a seed")
        return cls(values, [None] * len(values))

    def copy(self) -> "Dag":
        return Dag(list(self.values), list(self.recipe))

    @property
    def n_seeds(self) -> int:
        count = 0
        for recipe in self.recipe:
            if recipe is not None:
                break
            count += 1
        return count

    def __contains__(self, value: int) -> bool:
        return value in self._index

    def index_of(self, value: int) -> int:
        return self._index[value]

    def add(self, value: int, op: str, left: int, right: int) -> int:
        existing = self._index.get(value)
        if existing is not None:
            return existing
        self.values.append(value)
        self.recipe.append((op, left, right))
        self._index[value] = len(self.values) - 1
        return self._index[value]

    def apply_plan(self, plan: Plan, limit: int) -> "Dag":
        """Append a finished plan. This is math only: it does not touch registers."""
        for value, op, left, right in plan:
            if value in self:
                continue
            if left not in self or right not in self:
                raise ValueError(f"plan uses {left} or {right} before it exists")
            got = compute(op, self.values[self.index_of(left)], self.values[self.index_of(right)], limit)
            if got != value:
                raise ValueError(f"plan claimed {left} {op} {right} = {value}, got {got}")
            self.add(value, op, self.index_of(left), self.index_of(right))
        return self


@dataclass(frozen=True)
class Sketch:
    headroom: float
    route: str
    atoms: tuple[int, ...]
    clusters: tuple[tuple[int, ...], ...]
    gcd_all: int


@dataclass(frozen=True)
class Report:
    ok: bool
    length: int
    missing: tuple[int, ...] = ()
    error: Optional[str] = None


@dataclass(frozen=True)
class SolveResult:
    program: Program
    report: Report
    sketch: Sketch
    dag_instructions: int
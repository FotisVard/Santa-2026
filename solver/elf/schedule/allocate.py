"""Place a Dag into 48 registers. Recompute a number when keeping it would not fit."""

from __future__ import annotations

from elf.model import Dag, Instruction, Program, Puzzle
from elf.verify import MAX_INSTRUCTIONS, verify


class AllocationError(RuntimeError):
    pass


class _Allocator:
    def __init__(self, dag: Dag, n_regs: int) -> None:
        self.dag = dag
        self.n_regs = n_regs
        self.n_seeds = dag.n_seeds
        if self.n_seeds > n_regs:
            raise AllocationError("more seeds than registers")
        self.loc: dict[int, int] = {}
        self.owner: list[int | None] = [None] * n_regs
        self.pin: set[int] = set()
        self.computing: set[int] = set()
        self.instructions: list[Instruction] = []
        self.cursor = 0
        self.uses = self._uses()
        for index in range(self.n_seeds):
            self.loc[index] = index
            self.owner[index] = index

    def _uses(self) -> list[list[int]]:
        uses: list[list[int]] = [[] for _ in self.dag.values]
        for index, recipe in enumerate(self.dag.recipe):
            if recipe is None:
                continue
            _op, left, right = recipe
            uses[left].append(index)
            uses[right].append(index)
        return uses

    def _pending(self, node: int, skip: int | None = None) -> int | None:
        """Next consumer that has not been emitted yet.

        Nodes already walked by run() are finished, even if a later rebuild
        reaches back to an earlier recipe. Consumers on the rebuild stack
        still count: their reads have not happened.
        """
        soonest = None
        for user in self.uses[node]:
            if user == skip:
                continue
            if user < self.cursor and user not in self.computing:
                continue
            if soonest is None or user < soonest:
                soonest = user
        return soonest

    def _is_seed(self, node: int) -> bool:
        return self.dag.recipe[node] is None

    def _needed_later(self, node: int) -> bool:
        """True when some not-yet-emitted step still has to read this number or rebuild from it.

        A seed cannot be reconstructed. It stays while any descendant is still
        ahead, even if that descendant is currently in a register: spilling the
        descendant later would need the seed again.
        """
        if node in self.computing or self._pending(node) is not None:
            return True
        if not self._is_seed(node):
            return False
        seen: set[int] = set()
        stack = list(self.uses[node])
        while stack:
            user = stack.pop()
            if user in seen:
                continue
            seen.add(user)
            if user in self.computing or self._pending(user) is not None:
                return True
            stack.extend(self.uses[user])
        return False

    def _assign(self, dest: int, node: int) -> None:
        previous = self.owner[dest]
        if previous is not None and previous != node:
            self.loc.pop(previous, None)
        old = self.loc.get(node)
        if old is not None and old != dest:
            self.owner[old] = None
        self.owner[dest] = node
        self.loc[node] = dest

    def _victim(self) -> int:
        best_reg = None
        best_key = None
        for reg, node in enumerate(self.owner):
            if node is None or reg in self.pin or node in self.computing:
                continue
            future = self._pending(node)
            if self._is_seed(node) and self._needed_later(node):
                continue
            if future is None:
                key = (0, 0, reg)
            else:
                key = (1, -future, reg)
            if best_key is None or key < best_key:
                best_key = key
                best_reg = reg
        if best_reg is None:
            raise AllocationError("no register can be reused")
        return best_reg

    def _dest(self, node: int, left: int, right: int, left_reg: int, right_reg: int) -> int:
        for operand, reg in ((left, left_reg), (right, right_reg)):
            if self._pending(operand, skip=node) is None and not self._needed_later(operand):
                return reg
        for reg, owner in enumerate(self.owner):
            if owner is None and reg not in self.pin:
                return reg
        return self._victim()

    def ensure(self, node: int) -> int:
        placed = self.loc.get(node)
        if placed is not None:
            return placed
        recipe = self.dag.recipe[node]
        if recipe is None:
            raise AllocationError(f"seed {node} was overwritten and cannot be rebuilt")
        if node in self.computing:
            raise AllocationError("cycle while placing registers")
        self.computing.add(node)
        op, left, right = recipe
        left_reg = self.ensure(left)
        self.pin.add(left_reg)
        right_reg = self.ensure(right)
        self.pin.add(right_reg)
        # Reads happen before the write, so capture the source registers first.
        left_reg = self.loc[left]
        right_reg = self.loc[right]
        dest = self._dest(node, left, right, left_reg, right_reg)
        self.instructions.append(Instruction(op, left_reg, right_reg, dest))
        self._assign(dest, node)
        self.pin.discard(left_reg)
        self.pin.discard(right_reg)
        if dest != left_reg:
            self.pin.discard(left_reg)
        self.computing.remove(node)
        if len(self.instructions) > MAX_INSTRUCTIONS:
            raise AllocationError("register allocation exceeded 4096 instructions")
        return dest

    def run(self) -> list[Instruction]:
        for index in range(self.n_seeds, len(self.dag.values)):
            self.cursor = index
            self.pin.clear()
            self.ensure(index)
            self.pin.clear()
        return self.instructions


def allocate(dag: Dag, n_regs: int = 48) -> list[Instruction]:
    if any(target_recipe is None for target_recipe in dag.recipe[dag.n_seeds :]):
        raise AllocationError("non-seed node is missing a recipe")
    return _Allocator(dag, n_regs).run()

def place(puzzle: Puzzle, dag: Dag) -> Program:
    """The only door from a recipe to a program: assign registers, then check the rules."""
    instructions = allocate(dag, puzzle.registers)
    program = Program(puzzle.id, instructions)
    report = verify(puzzle, program)
    if not report.ok:
        raise ValueError(report.error or "checker rejected the program")
    return program


def placed_length(puzzle: Puzzle, dag: Dag) -> int | None:
    """How many instructions this recipe becomes, or None if it cannot be placed."""
    try:
        return len(place(puzzle, dag))
    except (AllocationError, ValueError):
        return None
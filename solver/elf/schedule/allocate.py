"""Place a recipe into 48 registers. One instruction per step."""

from __future__ import annotations

from elf.model import Instruction, Program, Puzzle, Dag


def place(puzzle: Puzzle, dag: Dag) -> Program:
    """Place the recipe into registers. Never overwrite a value that is still needed."""
    registers: list[int | None] = [None] * puzzle.registers
    for index, value in enumerate(puzzle.starting_values):
        registers[index] = value
    value_to_reg = {value: index for index, value in enumerate(puzzle.starting_values)}
    program = Program(puzzle_id=puzzle.id)
    needed = set(puzzle.targets)
    for value, op, left, right in dag.recipe:
        needed.add(value)
    for value, op, left, right in dag.recipe:
        left_reg = value_to_reg.get(left)
        right_reg = value_to_reg.get(right)
        if left_reg is None or right_reg is None:
            raise AllocationError(f"missing operand for {value} = {left} {op} {right}")
        dest = None
        for index, current in enumerate(registers):
            if current is None or current not in needed:
                dest = index
                break
        if dest is None:
            raise AllocationError(f"no free register for {value}")
        registers[dest] = value
        value_to_reg[value] = dest
        program.instructions.append(Instruction(op, left_reg, right_reg, dest))
        needed.discard(value)
    return program


class AllocationError(Exception):
    """Raised when a recipe cannot be placed into the registers."""
"""Elf Calculator solver: short arithmetic programs for Santa 2026."""

from elf.model import Instruction, Program, Puzzle, SolveResult
from elf.pipeline.solve_one import solve_one
from elf.verify import verify

__all__ = [
    "Instruction",
    "Program",
    "Puzzle",
    "SolveResult",
    "solve_one",
    "verify",
]
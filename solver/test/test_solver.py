"""Rules, backup recipe, search, registers, and the submission file."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from elf.construct.baseline import baseline_dag
from elf.io_csv import load_puzzles, load_submission, write_submission
from elf.model import Instruction, Program, Puzzle
from elf.pipeline.portfolio import remember
from elf.pipeline.solve_one import solve_one
from elf.schedule.allocate import allocate
from elf.structure.route import build_sketch
from elf.verify import verify


def toy() -> Puzzle:
    return Puzzle("example_0001", (3,), (1, 2, 5, 8), 9, 48)


def share() -> Puzzle:
    return Puzzle("share_0001", (3,), (21, 24, 45), 1000, 48)


class VerifyTests(unittest.TestCase):
    def test_official_program(self) -> None:
        program = Program(
            "example_0001",
            [
                Instruction("/", 0, 0, 1),
                Instruction("-", 0, 1, 2),
                Instruction("+", 0, 2, 3),
                Instruction("+", 0, 3, 4),
            ],
        )
        report = verify(toy(), program)
        self.assertTrue(report.ok, report.error)
        self.assertEqual(report.length, 4)

    def test_rejects_bad_arithmetic(self) -> None:
        puzzle = toy()
        same = Program("example_0001", [Instruction("-", 0, 0, 1)])
        self.assertFalse(verify(puzzle, same).ok)
        over = Program("example_0001", [Instruction("+", 0, 0, 1), Instruction("*", 1, 1, 2)])
        # 3+3=6, 6*6=36 > 9
        self.assertFalse(verify(puzzle, over).ok)
        empty = Program("example_0001", [Instruction("+", 1, 0, 2)])
        self.assertFalse(verify(puzzle, empty).ok)

    def test_in_place_division(self) -> None:
        puzzle = Puzzle("one", (3,), (1,), 9, 48)
        program = Program("one", [Instruction("/", 0, 0, 0)])
        self.assertTrue(verify(puzzle, program).ok)


class SolveTests(unittest.TestCase):
    def test_baseline_toy_is_legal(self) -> None:
        puzzle = toy()
        dag = baseline_dag(puzzle)
        program = Program(puzzle.id, allocate(dag, puzzle.registers))
        report = verify(puzzle, program)
        self.assertTrue(report.ok, report.error)
        self.assertGreaterEqual(report.length, puzzle.floor)
        self.assertLess(report.length, 20)

    def test_large_target_fits_in_registers(self) -> None:
        puzzle = Puzzle("big", (2,), (10**12,), 10**18, 48)
        dag = baseline_dag(puzzle)
        program = Program(puzzle.id, allocate(dag, puzzle.registers))
        report = verify(puzzle, program)
        self.assertTrue(report.ok, report.error)
        self.assertLess(report.length, 80)

    def test_solve_toy_matches_the_floor(self) -> None:
        result = solve_one(toy(), restarts=2, beam_width=3, seed=0)
        self.assertTrue(result.report.ok, result.report.error)
        self.assertLessEqual(result.report.length, 4)

    def test_solve_shared_targets_beats_separate_chains(self) -> None:
        puzzle = share()
        result = solve_one(puzzle, restarts=3, beam_width=3, seed=1)
        self.assertTrue(result.report.ok, result.report.error)
        # Building each target alone is about 10. Sharing should land near 5.
        self.assertLessEqual(result.report.length, 7)

    def test_sketch_routes(self) -> None:
        self.assertEqual(build_sketch(toy()).route, "tiny")
        wide = Puzzle("wide", (2,), (10**12,), 10**18, 48)
        self.assertEqual(build_sketch(wide).route, "loose")
        tight = Puzzle("tight", (5,), (80, 90), 100, 48)
        self.assertEqual(build_sketch(tight).route, "tight")

    def test_shared_core_beats_separate_binary(self) -> None:
    puzzle = Puzzle("core", (6,), (36, 48, 72, 96), 1000, 48)
    baseline = Program(puzzle.id, allocate(baseline_dag(puzzle), puzzle.registers))
    base_report = verify(puzzle, baseline)
    self.assertTrue(base_report.ok, base_report.error)
    result = solve_one(puzzle, restarts=2, beam_width=3, seed=0)
    self.assertTrue(result.report.ok, result.report.error)
    self.assertLess(result.report.length, base_report.length)


class FileTests(unittest.TestCase):
    def test_submission_roundtrip(self) -> None:
        puzzle = toy()
        result = solve_one(puzzle, restarts=1, beam_width=2, seed=0, use_ruin=False)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            csv_path = folder / "puzzles.csv"
            csv_path.write_text(
                "id,starting_values,targets,value_limit,registers\n"
                'example_0001,"[3]","[1, 2, 5, 8]",9,48\n',
                encoding="utf-8",
            )
            loaded = load_puzzles(csv_path)
            self.assertEqual(loaded[0].targets, (1, 2, 5, 8))
            out = folder / "submission.csv"
            write_submission([result.program], out)
            back = load_submission(out)
            self.assertEqual(len(back["example_0001"]), len(result.program))
            self.assertTrue(verify(puzzle, back["example_0001"]).ok)
            runs = folder / "runs"
            self.assertTrue(remember(runs, puzzle, result.program))
            self.assertFalse(remember(runs, puzzle, result.program))


if __name__ == "__main__":
    unittest.main()
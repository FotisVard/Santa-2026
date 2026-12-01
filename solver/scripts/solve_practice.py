"""Solve the labeled practice file and print where the instructions go."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from elf.pipeline.run_all import puzzles_or_die, run_all


def main() -> None:
    parser = argparse.ArgumentParser(description="Solve practice_puzzles.csv")
    parser.add_argument("--puzzles", default=str(ROOT / "data" / "practice_puzzles.csv"))
    parser.add_argument("--out", default=str(ROOT / "out" / "practice_submission.csv"))
    parser.add_argument("--runs", default=str(ROOT / "runs" / "practice"))
    parser.add_argument("--restarts", type=int, default=2)
    parser.add_argument("--beam-width", type=int, default=3)
    parser.add_argument("--limit", type=int, default=None, help="only the first N puzzles")
    parser.add_argument("--workers", type=int, default=1, help="puzzles to solve at the same time")
    parser.add_argument("--budget", type=float, default=None, help="seconds allowed for one puzzle")
    args = parser.parse_args()
    puzzles_or_die(args.puzzles)
    run_all(
        args.puzzles,
        args.out,
        args.runs,
        args.restarts,
        args.beam_width,
        args.limit,
        args.workers,
        args.budget,
    )


if __name__ == "__main__":
    main()
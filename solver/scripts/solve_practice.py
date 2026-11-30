"""Solve the labeled practice file and print where the instructions go."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from elf.pipeline.run_all import puzzles_or_die, run_all


def main() -> None:
    parser = argparse.ArgumentParser(description="Solve practice_puzzles.csv")
    parser.add_argument("--puzzles", default="data/practice_puzzles.csv")
    parser.add_argument("--out", default="out/practice_submission.csv")
    parser.add_argument("--runs", default="runs/practice")
    parser.add_argument("--restarts", type=int, default=2)
    parser.add_argument("--beam-width", type=int, default=3)
    parser.add_argument("--limit", type=int, default=None, help="only the first N puzzles")
    args = parser.parse_args()
    puzzles_or_die(args.puzzles)
    run_all(args.puzzles, args.out, args.runs, args.restarts, args.beam_width, args.limit)


if __name__ == "__main__":
    main()
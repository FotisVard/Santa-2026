# Elf Calculator solver

Python solver for Santa 2026. Each puzzle goes through the same pipeline: understand the targets, search for a short recipe, fit it into 48 registers, and reject it unless every rule holds.

csv -> sketch -> beam / baseline -> ruin + recombine -> registers -> verify -> submission.csv

## Run

From the solver directory:

python scripts/demo.py
python -m unittest discover -s tests -v

demo.py needs no download. It solves the official toy (3 -> 1, 2, 5, 8) and a shared example (21, 24, 45).

Put the Kaggle files in data/, then:

python scripts/solve_practice.py --limit 5
python scripts/build_submission.py

The shortest legal program for each puzzle is kept in runs/. A later run only replaces it when the new program is shorter and still legal.

OR-Tools is optional. Without it, recombination keeps the shortest complete recipe instead of mixing them.

pip install -r requirements.txt
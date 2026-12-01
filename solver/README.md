# Santa 2026 — The Elf Calculator

A Python solver for the [Santa 2026 Kaggle competition](https://www.kaggle.com/competitions/santa-2026). It writes the shortest legal arithmetic program it can find for every puzzle. The competition score is the total number of instructions across all 1,000 scored puzzles. Lower is better.

This file is the design note: what the problem actually is, which mathematical idea the code is built on, and why the files are split the way they are.

## The problem, without the contest wording

Each puzzle gives you a handful of starting numbers (often just one), a list of target numbers, a ceiling called `value_limit`, and 48 registers.

You may only do four things:

| Operation | Allowed when |
|---|---|
| `a + b` | the sum is at most the ceiling |
| `a - b` | `a > b`, so the result is a positive integer |
| `a * b` | the product is at most the ceiling |
| `a / b` | `b` divides `a` exactly |

Every number that appears, including every intermediate, must be an integer from 1 up to the ceiling. There are no negatives, no fractions, and no overflow past the ceiling.

The machine that runs the program is small:

- Register 0, 1, … start holding the starting numbers. The rest start empty.
- One instruction is `[op, i, j, d]`: read registers `i` and `j`, do the operation, write the result into register `d`.
- You may overwrite a register, including one you just read. The read happens first.
- At the end, every target must have appeared in some register at some point. It does not have to still be there.

A program for the official toy (`start = 3`, targets `1, 2, 5, 8`, ceiling `9`) is:

```text
["/", 0, 0, 1]    3/3 = 1
["-", 0, 1, 2]    3-1 = 2
["+", 0, 2, 3]    3+2 = 5
["+", 0, 3, 4]    3+5 = 8
```

Four instructions. That is also the floor for this puzzle: four targets that are not the starting value, so at least four new numbers are required.

## How the score is computed

Kaggle adds up the length of your program for every scored puzzle. There is no accuracy percentage and no trained model. A program that is wrong is rejected. A program that is right but long loses to a shorter one.

Two local numbers are printed so you can see the same thing before uploading:

- `instr` is the length of the program.
- `floor` is a lower bound. If the CSV has `lower_bound`, that is the floor. Otherwise the floor is "one new instruction per target that is not already a starting value".
- `ratio` is `instr / floor`. `1.00` means the program matches the floor. `2.00` means it is twice as long.
- `total` at the end of a run is the sum of `instr`. That is the score for the puzzles you just solved. A run with `--limit 5` is not comparable to the leaderboard.

## The mathematical idea

### A program is two problems pretending to be one

The contest asks for a list of register instructions. That list mixes two questions:

1. Which new numbers do I create, and from which earlier numbers?
2. Which of the 48 registers holds each number at each moment?

Those questions barely interact. A short recipe that needs 60 numbers alive at once may become a long program, because the machine has to forget a number and rebuild it. A clumsy recipe that only keeps two numbers alive fits in 48 registers with no extra instructions.

So the solver never searches in the space of instructions. It searches for a **recipe**, then a second stage places that recipe into registers. The recipe is a directed acyclic graph:

- A starting number is a root. It has no operation.
- Every other number is one operation on two earlier numbers.
- The length of the recipe is the number of operations. That is a lower bound on the program length. Register spills can only make the program longer, never shorter.

`Dag` in `elf/model.py` is the recipe. `Program` is the recipe after it has been placed in registers. `verify.py` only accepts a `Program`. Nothing is allowed to skip that check.

### You cannot beat one new number per missing target

Each instruction writes one number. If a target is not a starting value, some instruction must write it. Distinct targets need distinct writes. So

```text
floor >= number of targets that are not starting values
```

The official `lower_bound` column is often higher than that, because some targets also need helper numbers. Matching the floor means every instruction wrote either a target or a helper the bound already knew you needed. The whole contest is about not inventing extra helpers.

### The backup method, and why it loses

Any positive integer `n` can be built from `1` by the binary method: double, and add `1` when the next bit is set. `13` is `1101` in binary, so the chain is `1 → 2 → 3 → 6 → 12 → 13`. The number of steps is about `log2(n)` plus the number of `1` bits. Under this contest's ceiling the doubles never exceed `n`, so the method is legal whenever `n` itself is legal.

`plan_binary` in `elf/construct/backward.py` is that method. It is the backup. It always produces a legal recipe, and later targets reuse any power of two that was already built. It does not reuse anything else. Forty unrelated targets cost about forty separate logarithms. On the puzzles where the targets do not share factors, that is several times the floor, and that is where the leaderboard is decided.

### What actually shortens a program

A helper is worth creating only when more than one target uses it. The patterns that show up in this contest are simple once you look at the targets as a set instead of one at a time:

- **Common divisor.** If every target is divisible by `g`, build the smaller numbers `target / g` and multiply by `g` at the end. The intermediates stay smaller, and the division by `g` is shared.
- **Repeated cofactor.** Strip the small primes `2, 3, 5, 7, 11, 13` off each target. If the same large piece remains on two targets, build that piece once. Each target is then a few multiplications, not a fresh binary chain.
- **Repeated gap.** If many targets sit on an arithmetic progression, build the step once. Each next target is one addition.
- **A factor you already have.** If `target = q * f` and `f` is already in the recipe, build `q` and multiply. This is `plan_factor`. It is how `45` becomes `9 * 5` instead of a 6-step binary chain.

`shared_numbers` in `elf/structure/atoms.py` collects those shared pieces before the search starts. A cofactor that appears only once is ignored on purpose. Building it "just in case" adds a chain that nothing else uses, and the program gets longer. That happened in an early version on the example `3 → 21, 24, 45`: prebuilding `5` and `7` turned a 5-instruction program into a 6-instruction one.

The 5-instruction program for that example is the idea in one line. Start from `3`:

```text
3+3 = 6
6+6 = 12
12+12 = 24
24-3 = 21
21+24 = 45
```

`24` is a target and also the helper that finishes `45`. A search that builds each target from `1` by doubling never sees that.

### The forward search is a pool, not a path from 1

`plan_forward` in `elf/construct/closure.py` grows a small pool of numbers that look close to the target. Each layer it may:

- double or square a number it just discovered,
- combine that number with a starting value,
- combine that number with something discovered on an earlier layer.

The last point is the important one. `12 + 18` is invisible if both `12` and `18` were computed and the search is only allowed to touch the original seed. The pool is capped at about 30 partners so a puzzle with a huge ceiling stays cheap. Results are cached when the set of numbers we already have is still small, because the next target usually starts from that same set.

The search is not exhaustive. Depth is 4 layers (5 on tiny puzzles). It is good at short shared structure and bad at a 40-step chain. The binary method covers that second case, so every candidate list contains both. `candidate_plans` keeps the three shortest. A plan that creates a reusable factor may win a tie. It is not allowed to beat a strictly shorter plan. Extra credit for "maybe useful later" was tried and it picked longer programs.

Tiny puzzles, where every legal number is at most 300, skip the heuristic. `dag_from_exhaustive` closes the whole set under `+ - * /` and keeps only the ancestors of the targets. That is how the official toy hits the floor of 4.

### Search order matters because helpers are shared

The beam in `elf/construct/beam.py` does not build a full program. It keeps a few partial recipes and extends the ones that still look cheap.

The estimate for a missing target is "how long is the binary method from here, unless I already hold a divisor or a near difference?". The beam tries the cheapest two or three missing targets, and up to three plans for each. Recipes that contain the same numbers collapse to one entry. Recipes that cover a different subset of targets are kept even when they are longer, so a later mix has something to combine.

There is a second score besides length: how many numbers have to be alive at the same moment. A recipe wider than about 40 values is penalized. The machine only has 48 registers, and a wide recipe will pay for the spill later. Shorter and thinner wins.

Six restarts change the order in which targets are attempted (sorted, reversed, shuffled, clustered, smooth, greedy). The order changes which helpers exist when the next target is built. The plans themselves come from the same three generators. More restarts do not invent a new mathematical idea. They only reshuffle this one.

### Ruin and recombine

A greedy build locks in an early helper that a later target did not need. `ruin` deletes one helper and everything that depended on it, rebuilds the missing targets, and **keeps the result only when the placed program is shorter**. Comparing the number of recipe nodes is not enough: a smaller graph can spill into more instructions.

`recombine` does the opposite. It takes the recipes from every restart and asks which mix uses the fewest instructions:

- The shortest complete recipe is always a candidate.
- A shortest-path mix lets one target come from one restart and another target from a different restart, sharing a step when both can use it.
- If OR-Tools is installed and the mix mentions at most 400 numbers, a constraint solver picks one recipe per number, forces the targets to be built, forbids cycles, and minimizes the number of non-seed numbers. The real instruction count, after registers, is what decides the winner. OR-Tools is optional. Without it the other two candidates still run.

Past 400 numbers the constraint model is not worth the time. The mix is reduced to numbers that at least two searches agreed on, plus the seeds and the targets.

### Registers are a scheduling problem

Once the recipe is frozen, `elf/schedule/allocate.py` walks it in order and assigns registers.

A number is still needed when some later step has not yet read it. If a register must be reused, the allocator prefers a number that nobody will read again. If every remaining number is still needed, it spills the one whose next reader is furthest away and rebuilds it when that reader arrives. Rebuilding is just running the same recipe again, which is why the program can be longer than the graph.

Two rules keep that rebuild legal:

- A read is not "finished" just because the cursor has walked past it. A number that is being rebuilt right now still needs its inputs.
- A starting value cannot be rebuilt. It stays in a register while any descendant still has a future reader. Spilling that descendant later would need the starting value again. Forgetting this was a real bug: a wide recipe overwrote the seed, then crashed when it tried to recompute an earlier sum.

Seeds are pinned only while something still depends on them. A seed that nothing will read again may be overwritten, which matters when a puzzle starts with many seeds and only 48 registers.

The allocator does not search. If a recipe cannot be placed, that recipe is thrown away and another one is tried. The binary-method backup is always in that list, so a puzzle still gets a legal program.

### The checker is the last word

`verify.py` replays the instructions on 48 registers and applies the contest rules literally: known operator, registers in range, no read of an empty cell, subtraction strictly positive, division exact, every result inside `1 .. value_limit`, every target seen at least once, at most 4096 instructions. One failure rejects the program. The CSV writer also refuses a cell bigger than 131072 bytes.

Search code is allowed to be optimistic. The checker is not.

## Why the code is split this way

Each box answers one question. A box is not allowed to reach around the next box.

```text
data/*.csv
    |
    v
io_csv.py          read puzzles, write submission.csv
    |
    v
solve_one.py       one puzzle, end to end
    |
    +--> structure/     what is this puzzle?  (no search)
    |       features.py     gcd, clusters
    |       atoms.py        small factors, and shared_numbers
    |       route.py        tiny / tight / loose
    |
    +--> construct/     build a recipe (a Dag). no registers
    |       closure.py      short forward pool, and the exhaustive closer
    |       backward.py     binary method and factoring
    |       exact.py        the best few plans for one missing number
    |       baseline.py     binary method for every missing target
    |       beam.py         several partial recipes, then a shared core
    |
    +--> improve/       change a finished recipe
    |       ruin.py         delete a helper, keep the cut only if shorter
    |       recombine.py    mix the restarts, score the placed program
    |
    +--> schedule/allocate.py    recipe -> instructions in 48 registers
    |
    v
verify.py          reject anything illegal
    |
    v
portfolio.py       keep the shortest legal program we have ever found
    |
    v
out/submission.csv
```

The split is there for three reasons.

**The math stays testable.** A recipe can be checked with `compute` before it ever touches a register. A register bug cannot masquerade as a bad chain, and a bad chain cannot masquerade as a register bug. The wide-recipe crash above was found because the allocator is a separate function: the recipe was legal and the placement was not.

**The backup cannot be forgotten.** `solve_one` always places the binary-method recipe as well as the searched ones, and keeps whichever placed program is shorter and legal. A clever search that fails closed does not take the submission with it.

**The score is the placed length, not the graph length.** Ruin and recombine both call `allocate` and `verify` before they accept a change. A graph with fewer nodes is not automatically a better program.

`route.py` only chooses how hard to try:

| Route | When | What changes |
|---|---|---|
| `tiny` | ceiling and largest target are both ≤ 30 | deeper forward search, and the exhaustive closer |
| `tight` | ceiling is less than twice the largest target | multiplications of two numbers greater than 1 are slightly discouraged, because they are the operations most likely to hit the ceiling |
| `loose` | everything else | normal search |

Anything with a ceiling of 300 or less also gets the exhaustive closer, even if the route is not `tiny`. A low ceiling on a huge target is not a tiny puzzle. Multiplication has no room, but the number itself is still large.

## What happens to one puzzle

`solve_one` in `elf/pipeline/solve_one.py` is the only place that chooses the program.

1. `build_sketch` records the ceiling room, the route, a few small atoms, clusters of nearby targets, and the gcd.
2. For each restart, `beam_search` prebuilds shared numbers, then extends a beam. `ruin` may delete a helper.
3. On a small ceiling, the exhaustive closer adds one more recipe.
4. `recombine` mixes those recipes and keeps the mix with the shortest legal placement.
5. The binary-method recipe is placed too.
6. The shortest placement that `verify` accepts is returned.
7. `portfolio.remember` writes `runs/<id>.json` only when that program is legal and shorter than the one already stored.
8. `run_all` writes every saved program to `submission.csv`.

`runs/` is the memory between runs. Deleting it makes the next run start over. Leaving it there means a worse new idea cannot overwrite a better old program.

## Layout

```text
solver/
  README.md
  requirements.txt          standard library is enough; ortools is optional
  data/                     you put the Kaggle CSVs here
  out/                      submission files are written here
  runs/                     best program per puzzle
  elf/
    model.py                Puzzle, Instruction, Program, Dag
    verify.py               replay the contest rules
    io_csv.py               read and write CSV
    metrics.py              length, floor, ratio
    structure/              facts about a puzzle, no search
    construct/              recipes
    improve/                ruin and recombine
    schedule/allocate.py    registers
    pipeline/               solve_one, portfolio, run_all
  scripts/
    demo.py                 two built-in puzzles, no CSV
    solve_practice.py       data/practice_puzzles.csv
    build_submission.py     data/puzzles.csv
  tests/test_solver.py
```

`scripts/` has to sit next to `elf/`, not inside it. The scripts add their parent directory to the import path so `import elf` works.

## How to run it

From this directory, after the Kaggle zip has been unpacked into `data/`:

```bash
python scripts/demo.py
python -m unittest discover -s tests -v
python scripts/solve_practice.py --limit 5
python scripts/solve_practice.py
python scripts/build_submission.py
```

| Command | Reads | Writes |
|---|---|---|
| `demo.py` | nothing | prints two programs |
| `solve_practice.py` | `data/practice_puzzles.csv` | `out/practice_submission.csv` and `runs/practice/` |
| `build_submission.py` | `data/puzzles.csv` | `out/submission.csv` and `runs/scored/` |

Upload `out/submission.csv`. `sample_submission.csv` from Kaggle is only an example of the column names. The solver does not read it.

Optional, for the constraint-solver mix:

```bash
pip install -r requirements.txt
```

A line looks like this:

```text
practice_0007  14 instr  floor 8  ratio 1.75  route loose
puzzles 200  total 4800  wrote out/practice_submission.csv
```

Read `ratio` to see which puzzles are far from the floor. Read `total` only for a full run. That total is the number Kaggle will rank.

## What this design refuses to do

- It does not search the space of register instructions directly. The recipe is the object being optimized. Registers are a placement of that object.
- It does not trust a shorter graph. A change is kept only when the checked program is shorter.
- It does not prebuild a factor that only one target uses. Sharing is the only reason to create a helper early.
- It does not let a failed search erase the backup. The binary method is always placed and always allowed to win.
"""The solo, anchor and permuted two-slot parallel schedule (PREREG-vector-lane.md section 5), fixed by script from a seed before any run.

The cells are shuffled by the seed and paired by the circle method of a round-robin tournament. In each round every cell has exactly one
neighbour, no pair repeats, and over the 5 rounds a cell meets 5 different neighbours. An odd count gets a stand-in neighbour for one
cell per round (a cell that is not read in that pair). Slots alternate so that every cell has 2 or 3 of its 5 data runs in each slot; the
first seed variant that satisfies that is taken, and the variant is recorded.
"""
import itertools
import random

SEED = 20261203
ROUNDS = 5
SOLO_REPS = 3


def circle_rounds(items):
    """Round-robin rounds by the circle method. `items` has an even length; returns a list of rounds of (a, b) pairs."""
    n = len(items)
    assert n % 2 == 0 and n >= 2
    arr = list(items)
    rounds = []
    for _ in range(n - 1):
        rounds.append([(arr[i], arr[n - 1 - i]) for i in range(n // 2)])
        arr = [arr[0]] + [arr[-1]] + arr[1:-1]
    return rounds


def _assign_slots(rounds, rng):
    """Slots A and B for every pair, greedy on the count of A so far, ties by the seeded coin. Returns (assignment, counts) or None."""
    a_count = {}
    seen = {}
    out = []
    for rnd in rounds:
        this = []
        for (x, y) in rnd:
            if y is None:
                y_real = False
            else:
                y_real = True
            fx = a_count.get(x, 0) - (seen.get(x, 0) - a_count.get(x, 0))
            fy = (a_count.get(y, 0) - (seen.get(y, 0) - a_count.get(y, 0))) if y_real else 0
            if fx < fy or (fx == fy and rng.random() < 0.5):
                sx, sy = "A", "B"
            else:
                sx, sy = "B", "A"
            for c, s in ((x, sx), (y, sy)):
                if c is None:
                    continue
                seen[c] = seen.get(c, 0) + 1
                if s == "A":
                    a_count[c] = a_count.get(c, 0) + 1
            this.append((x, sx, y, sy))
        out.append(this)
    return out, a_count, seen


def build_schedule(cells, seed=SEED, rounds=ROUNDS, solo_reps=SOLO_REPS):
    cells = sorted(cells)
    n = len(cells)
    if n < rounds + 1:
        raise ValueError(f"{n} cells cannot give {rounds} rounds with distinct neighbours; need at least {rounds + 1}")
    for variant in range(200):
        rng = random.Random(seed + variant)
        order = list(cells)
        rng.shuffle(order)
        items = order + ([None] if n % 2 else [])
        rnds = circle_rounds(items)[:rounds]
        assign, a_count, seen = _assign_slots(rnds, rng)
        if all(2 <= a_count.get(c, 0) <= 3 for c in cells):
            break
    else:
        raise RuntimeError("no seed variant gave 2 or 3 runs per slot for every cell")
    pairs = []
    for r, this in enumerate(assign, start=1):
        for j, (x, sx, y, sy) in enumerate(this):
            if y is None or x is None:
                real, rs = (x, sx) if y is None else (y, sy)
                other = [c for c in cells if c != real]
                stand = random.Random(f"{seed}/{r}/{real}").choice(other)
                pairs.append({"round": r, "pair": f"r{r}p{j}", "a": {"cell": real, "slot": rs, "data": True},
                              "b": {"cell": stand, "slot": "B" if rs == "A" else "A", "data": False}, "standin": True})
            else:
                pairs.append({"round": r, "pair": f"r{r}p{j}", "a": {"cell": x, "slot": sx, "data": True},
                              "b": {"cell": y, "slot": sy, "data": True}, "standin": False})
    arng = random.Random(f"{seed}/anchors")
    aorder = list(cells)
    arng.shuffle(aorder)
    anchors = [{"cell": c, "slot": "A" if i % 2 == 0 else "B"} for i, c in enumerate(aorder)]
    solo = [{"cell": c, "rep": rep} for rep in range(1, solo_reps + 1) for c in cells]
    return {"seed": seed, "variant": variant, "rounds": rounds, "cells": cells, "solo": solo,
            "anchors": anchors, "pairs": pairs}


def check_schedule(s):
    """Raise AssertionError unless the properties of PREREG section 5 hold. Used by the tests and by `plan`."""
    cells = s["cells"]
    seen_pairs = set()
    per_cell_slots = {c: [] for c in cells}
    per_cell_neigh = {c: [] for c in cells}
    for r in range(1, s["rounds"] + 1):
        in_round = [p for p in s["pairs"] if p["round"] == r]
        count = {c: 0 for c in cells}
        for p in in_round:
            assert p["a"]["slot"] != p["b"]["slot"]
            for side, other in (("a", "b"), ("b", "a")):
                if p[side]["data"]:
                    count[p[side]["cell"]] += 1
                    per_cell_slots[p[side]["cell"]].append(p[side]["slot"])
                    per_cell_neigh[p[side]["cell"]].append(p[other]["cell"])
            if not p["standin"]:
                key = frozenset((p["a"]["cell"], p["b"]["cell"]))
                assert key not in seen_pairs, "a pair repeats"
                seen_pairs.add(key)
        assert all(v == 1 for v in count.values()), f"round {r}: a cell does not run exactly once"
    for c in cells:
        assert 2 <= per_cell_slots[c].count("A") <= 3 and 2 <= per_cell_slots[c].count("B") <= 3, f"{c}: slot balance"
    for c in cells:
        real = [n for p in s["pairs"] if not p["standin"] for n in [p["b"]["cell"] if p["a"]["cell"] == c else
                                                                    p["a"]["cell"] if p["b"]["cell"] == c else None] if n]
        assert len(real) == len(set(real)), f"{c}: a neighbour repeats"
    return True


def solo_topups(solo, rows, valid, max_repeats=2):
    """The solo runs to repeat (PREREG section 7): a scheduled (cell, rep) with no valid row, in schedule order, and with fewer than
    1 + `max_repeats` rows so far (an invalid run is repeated at most twice). `valid(row)` is the verdict's rule for a solo row."""
    out = []
    for r in solo:
        arm, ds = split_cell(r["cell"])
        mine = [x for x in rows if x.get("mode") == "solo" and x.get("backend") == arm and x.get("dataset") == ds and x.get("rep") == r["rep"]]
        if not any(valid(x) for x in mine) and len(mine) < 1 + max_repeats:
            out.append(r)
    return out


def cell_id(arm, dataset):
    return f"{arm}/{dataset}"


def split_cell(cid):
    arm, dataset = cid.split("/", 1)
    return arm, dataset


def small_cells(arms_support):
    """The cells of the small size: every (arm, dataset) with size small where the arm offers the dataset's metric.

    `arms_support` is {arm: set of metrics}. tiervec is not scheduled.
    """
    from .datasets import SPECS
    out = []
    for arm, metrics in sorted(arms_support.items()):
        for ds, spec in sorted(SPECS.items()):
            if spec.size == "small" and spec.engine_metric in metrics:
                out.append(cell_id(arm, ds))
    return out


__all__ = ["SEED", "build_schedule", "check_schedule", "cell_id", "split_cell", "small_cells", "solo_topups", "circle_rounds", "itertools"]

#!/usr/bin/env python3
"""Prove that two copies of the frozen rows are the same numbers, or say which rows and columns differ.

    uv run --no-project python -I compare_copies.py SIGMOD_DRAFT.csv LANDING_FREEZE.csv [--sums SHA256SUMS]

Level 1: byte equality (sha256). Level 2 (when bytes differ): the header as a SET of columns, then the
rows matched by run_id and compared column by column (a different column order or line order is not a
different number). Prints every differing row and column (at most 40), the first differing byte and
line, and whether the SHA256SUMS line of the first copy still names it.
Exit 0: byte-equal or row-set-equal. Exit 1: a row or column or value differs. Exit 2: unreadable.
Stdlib only.
"""
import argparse
import csv
import hashlib
import sys
from collections import Counter

csv.field_size_limit(1 << 24)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def first_diff(a, b):
    da, db = open(a, "rb").read(), open(b, "rb").read()
    n = min(len(da), len(db))
    i = next((k for k in range(n) if da[k] != db[k]), n)
    return i, da[:i].count(b"\n") + 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--sums")
    x = ap.parse_args()
    try:
        sa, sb = sha(x.a), sha(x.b)
        ra = list(csv.DictReader(open(x.a, newline="")))
        rb = list(csv.DictReader(open(x.b, newline="")))
        ha = list(csv.reader(open(x.a, newline="")))[0]
        hb = list(csv.reader(open(x.b, newline="")))[0]
    except (OSError, IndexError) as exc:
        print(f"cannot read: {exc}", file=sys.stderr)
        return 2
    print(f"A {x.a}\n  sha256 {sa}  rows {len(ra)}  columns {len(ha)}")
    print(f"B {x.b}\n  sha256 {sb}  rows {len(rb)}  columns {len(hb)}")
    if x.sums:
        listed = {}
        for ln in open(x.sums):
            if ln.strip():
                h, name = ln.split(None, 1)
                listed[name.strip().lstrip("*")] = h
        base = x.a.rsplit("/", 1)[-1]
        print(f"SHA256SUMS lists A as {listed.get(base)}: {'matches the file' if listed.get(base) == sa else 'DOES NOT match the file'}")
    if sa == sb:
        print("RESULT: byte-identical")
        return 0
    i, line = first_diff(x.a, x.b)
    print(f"bytes differ: first at offset {i} (line {line})")
    only_a, only_b = [c for c in ha if c not in hb], [c for c in hb if c not in ha]
    print(f"columns only in A: {len(only_a)} {only_a[:8]}; only in B: {len(only_b)} {only_b[:8]}")
    print(f"common columns in the same order: {[c for c in ha if c in hb] == [c for c in hb if c in ha]}")
    key = ("lane", "backend", "workload", "scale", "rep", "durability_class", "engine_backend", "gav")
    kk = [k for k in key if k in ha and k in hb]
    ka = lambda r: tuple(r[k] for k in kk)  # noqa: E731
    ia, ib = {ka(r): r for r in ra}, {ka(r): r for r in rb}
    rid = Counter(r["run_id"] for r in ra)
    print(f"row key {kk}: unique in A: {len(ia) == len(ra)}, in B: {len(ib) == len(rb)} "
          f"(run_id alone repeats on {sum(1 for v in rid.values() if v > 1)} values: the relaxed and strict rows of a cell share one)")
    dup = (len(ia) != len(ra)) or (len(ib) != len(rb))
    miss_a, miss_b = sorted(set(ib) - set(ia)), sorted(set(ia) - set(ib))
    print(f"rows only in A: {len(miss_b)} {miss_b[:4]}; only in B: {len(miss_a)} {miss_a[:4]}")
    common = [c for c in ha if c in hb]
    diffs, shown = Counter(), 0
    for k in sorted(set(ia) & set(ib)):
        for c in common:
            if ia[k][c] != ib[k][c]:
                diffs[c] += 1
                if shown < 40:
                    print(f"  DIFF {k} column={c}: A={ia[k][c][:60]!r} B={ib[k][c][:60]!r}")
                    shown += 1
    print(f"value differences by column: {dict(diffs)}")
    same = not (only_a or only_b or miss_a or miss_b or diffs or dup)
    print("RESULT: " + ("bytes differ, ROW-SET EQUAL (same numbers; the files differ in column order only)"
                        if same else "ROW SETS DIFFER"))
    return 0 if same else 1


if __name__ == "__main__":
    sys.exit(main())

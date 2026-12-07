#!/usr/bin/env python3
"""Compare every file of two output directories by sha256; for a differing text file print the first differing line.

    uv run --no-project python -I compare_dirs.py DIR_A DIR_B [--ignore REGEX]

Walks both trees, matches files by relative path, reports files only in one tree, files whose sha256
differs (with the first differing line of each, 200 chars) and the count of identical files.
Exit 0: identical trees. Exit 1: any difference. Stdlib only.
"""
import argparse
import hashlib
import os
import re
import sys


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def walk(root):
    out = {}
    for dp, _dn, fn in os.walk(root):
        for f in fn:
            p = os.path.join(dp, f)
            out[os.path.relpath(p, root)] = p
    return out


def first_line_diff(a, b):
    try:
        la, lb = open(a, errors="replace").read().split("\n"), open(b, errors="replace").read().split("\n")
    except OSError:
        return None
    for i, (x, y) in enumerate(zip(la, lb), 1):
        if x != y:
            return i, x[:200], y[:200]
    if len(la) != len(lb):
        return min(len(la), len(lb)) + 1, "(end of A)" if len(la) < len(lb) else "...", "(end of B)" if len(lb) < len(la) else "..."
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--ignore", default=r"^$")
    x = ap.parse_args()
    ig = re.compile(x.ignore)
    fa, fb = walk(x.a), walk(x.b)
    keys = sorted(k for k in set(fa) | set(fb) if not ig.search(k))
    same = diff = 0
    bad = False
    for k in keys:
        if k not in fa or k not in fb:
            print(f"ONLY IN {'A' if k in fa else 'B'}: {k}")
            bad = True
            continue
        if sha(fa[k]) == sha(fb[k]):
            same += 1
            continue
        diff += 1
        bad = True
        d = first_line_diff(fa[k], fb[k])
        print(f"DIFFERENT: {k}")
        if d:
            print(f"   first differing line {d[0]}:\n   A: {d[1]}\n   B: {d[2]}")
    print(f"files compared: {len(keys)}  identical: {same}  different: {diff}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

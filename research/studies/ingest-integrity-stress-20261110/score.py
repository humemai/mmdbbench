#!/usr/bin/env python3
"""REMOVE WHEN: the study (README.md in this folder) is scored and its N per path and wheel is quoted in arcadedb-python#336.
score.py: reads results/cells/*.jsonl and prints, per wheel and path, the cycles and the classes (silent = THE LOSS, outcome, raised, harness, clean), the sentence "0 of N cycles" with
the rate bound 3 / N (95 percent, rule of three) and the equal-N check of base against candidate. Never prints "no loss".
usage: python -I score.py --results DIR [--smoke]      python -I score.py --selftest      python -I score.py --estimate DIR   (hours for N = 300 from a smoke directory; ESTIMATE)
"""
import argparse
import collections
import glob
import json
import os
import sys
import tempfile

CLASSES = ("silent", "outcome", "raised", "harness", "clean")
TARGET_N = 300


def read(results):
    recs = []
    for f in sorted(glob.glob(os.path.join(results, "cells", "*.jsonl"))):
        arm = os.path.basename(f).split("-")[0]   # native, jvm, cand_native, cand_jvm: a candidate cell records its BACKEND in "wheel" (2026-11-10: the first candidate smoke merged both into one row)
        for line in open(f):
            if line.strip():
                r = json.loads(line)
                r["arm"] = arm
                recs.append(r)
    return recs


def table(recs):
    t = collections.defaultdict(lambda: collections.Counter())
    for r in recs:
        t[(r.get("arm", r["wheel"]), r["path"])][r["class"]] += 1
    return t


def sentence(c):
    n = sum(c.values())
    lost = c["silent"] + c["outcome"]
    if n == 0:
        return "no cycle ran"
    if lost == 0:
        return "0 of %d cycles lost or changed a row; the rate is below %.4f at 95 percent (3 / N)" % (n, 3.0 / n)
    return "%d of %d cycles lost or changed a row (silent %d, outcome %d); a rate of %.4f, read each replay line" % (lost, n, c["silent"], c["outcome"], lost / n)


def report(recs, smoke):
    t = table(recs)
    out = ["wheel path cycles " + " ".join(CLASSES)]
    for (wheel, path), c in sorted(t.items()):
        out.append("%s %s %d %s" % (wheel, path, sum(c.values()), " ".join(str(c[k]) for k in CLASSES)))
    out.append("")
    for (wheel, path), c in sorted(t.items()):
        out.append("%s %s: %s" % (wheel, path, sentence(c)))
    wheels = sorted({w for w, _ in t})
    paths = sorted({p for _, p in t})
    out.append("")
    for p in paths:
        ns = {w: sum(t[(w, p)].values()) for w in wheels if (w, p) in t}
        if len(set(ns.values())) > 1:
            out.append("EQUAL-N FAIL %s: %s (the base needs as many cycles as the candidate)" % (p, ns))
        if not smoke and any(n < TARGET_N for n in ns.values()):
            out.append("BELOW TARGET %s: %s of %d" % (p, ns, TARGET_N))
    bad = [r for r in recs if r["class"] in ("silent", "outcome", "raised", "harness")]
    out.append("")
    out.append("cycles to read: %d" % len(bad))
    for r in bad[:40]:
        out.append("  %s %s %s: %s; replay: stress.py --replay %s --wheel %s" % (r["class"], r["wheel"], r["path"], r.get("raised") or r.get("error") or {"call": r.get("after_call"), "reopen": r.get("after_reopen")}, r["seed"], r["wheel"]))
    return "\n".join(out)


def estimate(results):
    recs = read(results)
    per = collections.defaultdict(list)
    for r in recs:
        if "cycle_s" in r:
            per[(r["wheel"], r["path"])].append(r["cycle_s"])
    total = 0.0
    lines = []
    for (wheel, path), v in sorted(per.items()):
        mean = sum(v) / len(v)
        total += mean * TARGET_N
        lines.append("%s %s: mean %.2f s per cycle over %d smoke cycles" % (wheel, path, mean, len(v)))
    procs = len(per) * (TARGET_N // 25 + 1)
    lines.append("ESTIMATE (smoke means, not the study): %.1f h of cycles for N = %d on %d (wheel, path) pairs, plus about %d processes of start-up" % (total / 3600, TARGET_N, len(per), procs))
    return "\n".join(lines)


def selftest():
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "cells"))
        base = {"plan": {}, "cycle_s": 1.0}
        with open(os.path.join(d, "cells", "native-many-p00.jsonl"), "w") as f:
            for i in range(10):
                f.write(json.dumps(dict(base, wheel="native", path="many", seed="s:%d" % i, **{"class": "clean"})) + "\n")
            f.write(json.dumps(dict(base, wheel="native", path="many", seed="s:x", raised="boom", **{"class": "raised"})) + "\n")
        with open(os.path.join(d, "cells", "jvm-many-p00.jsonl"), "w") as f:
            for i in range(10):
                f.write(json.dumps(dict(base, wheel="jvm", path="many", seed="j:%d" % i, **{"class": "clean" if i else "silent"})) + "\n")
        recs = read(d)
        text = report(recs, smoke=True)
        assert "native many: 0 of 11 cycles lost" in text and "3 / N" in text, text
        assert "jvm many: 1 of 10 cycles lost" in text, text
        assert "EQUAL-N FAIL many" in text, text
        assert "no loss" not in text.lower().replace("0 of", "")
        assert "BELOW TARGET" in report(recs, smoke=False)
        assert "ESTIMATE" in estimate(d)
    print("score selftest ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--estimate")
    a = ap.parse_args()
    if a.selftest:
        selftest()
        return 0
    if a.estimate:
        print(estimate(a.estimate))
        return 0
    recs = read(a.results)
    if not recs:
        print("score.py: no result lines in %s" % a.results, file=sys.stderr)
        return 2
    print(report(recs, a.smoke))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""estimate.py: hours per branch and for the queue, from the durations LOGGED by the post3 candidate build on the laptop (2026-11-14), by script.
Run: uv run --no-project python -I estimate.py [--logs DIR]
REMOVE WHEN: post4 is released. Written 2026-11-14.

INPUT (logged, laptop, warm layers and a seeded Maven repo, cores 0-3,8-15 for the builds and 0-3,8-13 for the tests, one candidate = 11 commits):
  build-jvm.out    stamps of `jvm: scripts/build.sh` and `jvm wheel ... sha256` (the JVM wheel build)
  build-native.out stamps of `native: docker run` and `native wheel ... sha256` (image build, wheel, gates, glibc 2.28 smoke)
  test.out         `stage X start` / `stage X end` stamps of the four test stages
ASSUMPTIONS (labelled; none is a measurement on the mini; the pilot of the lane kit measured the P-thread factor only as an assumption too):
  slowdown of the mini against the laptop for this work, by cpu set:
    E 12-17 (six E cores at 1.8 GHz max, the bulk lane of DECISIONS #338): tests x3.0 (single-thread bound, laptop 4+ GHz cores), builds x4.0 (parallel native-image on 6 E cores against 12)
    wide 0-17 minus the harness (six P cores as 12 threads at 2.5 GHz turbo off, plus E cores): tests x1.5 (the lane kit's own assumption), builds x2.0
  first-job extras on the mini (cold layers, downloads: Maven Central 470 MB, Debian apt, astral.sh uv, PyPI build tools, dnf): jvm +8 min, native +12 min, tests +10 min (uv cache), once
  the post3 laptop run is ONE candidate; a branch of the queue has 1 to 3 Java files in each tree, so a build costs about the same
"""
import argparse
import os
import re
import sys
from datetime import datetime

DEFAULT_LOGS = "$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/post3-candidate-local-20261114/logs"
STAMP = r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d)"
FACTORS = {"E 12-17 (bulk lane)": {"test": 3.0, "build": 4.0}, "wide 0-17": {"test": 1.5, "build": 2.0}}
EXTRA_FIRST_MIN = {"jvm": 8, "native": 12, "tests": 10}
QUEUE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "queue-post4.txt")


def queue_rows():
    rows = []
    for ln in open(QUEUE):
        if ln.strip() and not ln.lstrip().startswith("#"):
            f = [x.strip() for x in ln.split("|")]
            rows.append((f[0].replace("perf/388-", ""), f[1]))
    return rows


BRANCHES, SIDES = (list(x) for x in zip(*queue_rows()))


def ts(s):
    return datetime.fromisoformat(s)


def read(p):
    with open(p, errors="replace") as fh:
        return fh.read()


def durations(logs):
    out = {}
    j = read(os.path.join(logs, "build-jvm.out"))
    a = re.search(STAMP + r" jvm: scripts/build\.sh", j)
    b = re.search(r"jvm wheel \S+ sha256 \S+ engine \S+ jre \S+ " + STAMP, j)
    out["jvm_build"] = (ts(b.group(1)) - ts(a.group(1))).total_seconds()
    n = read(os.path.join(logs, "build-native.out"))
    a = re.search(STAMP + r" native: docker run", n)
    b = re.search(r"native wheel \S+ sha256 \S+ engine \S+ source \S+ " + STAMP, n)
    out["native_build"] = (ts(b.group(1)) - ts(a.group(1))).total_seconds()
    m = re.search(r"Finished generating 'libarcadedb' in (\d+)m (\d+)s", n)
    out["native_image_only"] = int(m.group(1)) * 60 + int(m.group(2)) if m else None
    t = read(os.path.join(logs, "test.out"))
    for st in ("jvm-changed", "jvm-full", "native-changed", "native-full"):
        a = re.search(STAMP + r" stage " + st + r" start", t)
        b = re.search(STAMP + r" stage " + st + r" end", t)
        out[st.replace("-", "_")] = (ts(b.group(1)) - ts(a.group(1))).total_seconds()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--logs", default=DEFAULT_LOGS)
    a = ap.parse_args()
    d = durations(a.logs)
    print("INPUT (laptop, post3 candidate, logged): " + "; ".join(f"{k} {v / 60:.1f} min" for k, v in d.items() if v is not None))
    print("ASSUMPTIONS: " + "; ".join(f"{k}: tests x{v['test']}, builds x{v['build']}" for k, v in FACTORS.items()) + f"; first-job extras (min) {EXTRA_FIRST_MIN}")
    print()
    for label, f in FACTORS.items():
        rows = []
        tot = 0.0
        for i, (b, side) in enumerate(zip(BRANCHES, SIDES)):
            build = (d["jvm_build"] + d["native_build"]) * f["build"]
            tests = d["jvm_changed"] + d["native_changed"]
            if side in ("jvm", "both"):
                tests += d["jvm_full"]
            if side in ("native", "both"):
                tests += d["native_full"]
            tests *= f["test"]
            h = (build + tests) / 3600.0
            first = (EXTRA_FIRST_MIN["jvm"] + EXTRA_FIRST_MIN["native"] + EXTRA_FIRST_MIN["tests"]) / 60.0 if i == 0 else 0.0
            quick = ((d["jvm_build"] + d["native_build"]) * f["build"] + (d["jvm_changed"] + d["native_changed"]) * f["test"]) / 3600.0
            tot += h + first
            rows.append((b, side, build / 3600.0, tests / 3600.0, h + first, quick))
        print(f"### cpu set {label}")
        print("| branch | side | builds h | tests h | hours (first job incl. cold extras) | quick loop h (builds + changed tests only) |")
        print("|---|---|---|---|---|---|")
        for b, side, bh, th, h, q in rows:
            print(f"| {b} | {side} | {bh:.2f} | {th:.2f} | {h:.2f} | {q:.2f} |")
        print(f"| TOTAL queue of {len(rows)}, one at a time | | | | {tot:.1f} | |")
        print()
    laptop = [(d["jvm_build"] + d["native_build"] + d["jvm_changed"] + d["native_changed"] + d["jvm_full"] + d["native_full"]) / 3600.0]
    print(f"For comparison, the laptop run of the post3 candidate took {laptop[0]:.2f} h end to end (both builds and all four stages); CI builds the native image alone in about 100 minutes of a crowded pool (DECISIONS #334).")
    return 0


if __name__ == "__main__":
    sys.exit(main())

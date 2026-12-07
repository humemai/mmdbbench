#!/usr/bin/env python3
"""timing_screen.py [--min-ms 5] [--ratio 1.3]: first-pass screen of every time and rate figure in this sweep's outputs against the saved
output of the previous sweep (2026-10-09, main fd407f1bc0, read in place; own out/*.base-* for the 2026-10-10 additions; same file name = same repro, same JDK). NOT a performance claim: one run per arm, the arms were run
hours apart (cores 4-5 then 6-7, other work on the laptop), so only large and consistent differences are candidates for the interleaved
A/B re-run under the repetition rule. For every line whose text (numbers removed) is the same in both files the figures are paired;
ratio = new/old for a time (>1 = new slower) and old/new for a rate (>1 = new slower). Prints the pairs outside [1/ratio, ratio]
whose both values are at least --min-ms milliseconds (times only), grouped per file, and a per-file median ratio.
"""
import difflib, glob, os, re, statistics, sys

S = os.path.dirname(os.path.abspath(__file__))
PREV = os.path.join(S, "..", "regression-sweep-fd407f1bc0-20261009", os.environ.get("SWEEP_OUT", "out"))
BASE = os.path.join(S, os.environ.get("SWEEP_OUT", "out"))
NEW = os.path.join(S, os.environ.get("SWEEP_OUT", "out"))
NUM = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)\s?(ms|µs|μs|us|ns|sec|secs|seconds|s|min|M/s|K/s|ops/s|rows/s|docs/s|qps|MB/s)\b")
TO_MS = {"ms": 1, "µs": 1e-3, "μs": 1e-3, "us": 1e-3, "ns": 1e-6, "s": 1000, "sec": 1000, "secs": 1000, "seconds": 1000, "min": 60000}
args = sys.argv[1:]
min_ms = float(args[args.index("--min-ms") + 1]) if "--min-ms" in args else 5.0
thr = float(args[args.index("--ratio") + 1]) if "--ratio" in args else 1.3


def read(p):
    out = []
    for l in open(p, errors="replace").read().splitlines():
        if l.startswith("#") or l.startswith("image "):
            continue
        out.append(l)
    return out


def skel(l):
    return NUM.sub("<N>", l)


def figs(l):
    r = []
    for m in NUM.finditer(l):
        v = float(m.group(1).replace(",", ""))
        r.append((v, m.group(2)))
    return r


tot = 0
cand = {}
for bf in glob.glob(os.path.join(PREV, "*", "*.new-*.txt")):
    cand[os.path.relpath(bf, PREV).replace(".new-", ".base-")] = bf
for bf in glob.glob(os.path.join(BASE, "*", "*.base-*.txt")):
    cand[os.path.relpath(bf, BASE)] = bf
for rel, bf in sorted(cand.items()):
    nf = os.path.join(NEW, rel.replace(".base-", ".new-"))
    if not os.path.exists(nf):
        continue
    a, b = read(bf), read(nf)
    sa, sb = [skel(x) for x in a], [skel(x) for x in b]
    sm = difflib.SequenceMatcher(None, sa, sb, autojunk=False)
    pairs = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != "equal":
            continue
        for k in range(i2 - i1):
            fa, fb = figs(a[i1 + k]), figs(b[j1 + k])
            for (va, ua), (vb, ub) in zip(fa, fb):
                if ua != ub or va <= 0 or vb <= 0:
                    continue
                if ua in TO_MS:
                    ma, mb = va * TO_MS[ua], vb * TO_MS[ub]
                    r = mb / ma
                    big = ma >= min_ms and mb >= min_ms
                else:
                    r = va / vb
                    big = True
                pairs.append((r, big, a[i1 + k].strip()[:100], va, vb, ua))
    if not pairs:
        continue
    rs = [p[0] for p in pairs if p[1]]
    med = statistics.median(rs) if rs else float("nan")
    flagged = [p for p in pairs if p[1] and (p[0] >= thr or p[0] <= 1 / thr)]
    tot += len(flagged)
    print(f"== {rel}: {len(pairs)} figures, {len(rs)} above {min_ms} ms, median new/old {med:.2f}, flagged {len(flagged)}")
    for r, _, line, va, vb, u in flagged[:12]:
        print(f"   {r:5.2f}  {va:g} -> {vb:g} {u}   | {line}")
print("flagged total", tot)

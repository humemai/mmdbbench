#!/usr/bin/env python3
"""REMOVE WHEN: the reopen-first-query-ab-laptop study is finished. dry_report.py [--write]: after the untimed dry run (dry.sh through quiet_build; dry.log, dry/) has finished, prints the README sections "Dry run" and "ESTIMATE (from the dry run)" computed from dry.log, dry/ab/*.txt and the dry templates' MANIFEST;
with --write it replaces the markers @@DRY@@ and @@ESTIMATE@@ in README.md. Options: --readme PATH, --log PATH, --dry PATH, --manifest PATH (tests use copies).
The dry run has no gates, so the seconds between two 'done' lines of dry.log are the seconds of one run (template copy + sync, process start, open, queries, close, taking the lock). The estimate is a MODEL, not a measurement: per arm, FIXED = the median dry seconds of d1 (the smallest shape: process start,
copy, 101 queries), and a run at the full shape = FIXED + 50 x (dry seconds - FIXED) (the dry shapes are 1/50 of the full ones; the size-dependent part is assumed linear in size). A round = REPS runs x 3 arms x the units' seconds + (5 units x 3 arms x REPS) x 30 s gate/cool-down;
typical = 13 rounds + 2 top-up rounds, cap = rounds 0..24; sidecars = the d4 heap sweep (rounds < 3) at the modelled d4 seconds; the template build (one-off) = 50 x the dry build seconds. States the 120 s worst case of the gates."""
import glob, os, re, statistics, sys, time
H = os.path.dirname(os.path.abspath(__file__))
def arg(n, d): return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
README, LOG, DRY = arg("--readme", f"{H}/README.md"), arg("--log", f"{H}/dry.log"), arg("--dry", f"{H}/dry")
MAN = arg("--manifest", os.path.expanduser("~/build-scratch/reopen-first-query-ab/tpl-dry/MANIFEST"))
UNITS = ["d1", "d2", "d3", "d4", "d4w"]; REPS = 3; HEAPS = 6; SIDE = 3; SF = 50
log = open(LOG, errors="replace").read().splitlines(); mt = time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(LOG)))
def secs(s): h, m, x = map(int, s.split(":")); return h * 3600 + m * 60 + x
prev, per, side, t_first, t_last, first = None, {}, [], None, None, True
for l in log:
    m = re.match(r"(\d\d:\d\d:\d\d) dry run starts", l)
    if m: prev = secs(m.group(1)); t_first = m.group(1)
    m = re.match(r"(\d\d:\d\d:\d\d) template \w+ built in", l)
    if m: prev = secs(m.group(1))
    m = re.match(r"(\d\d:\d\d:\d\d) (\w+) ([ABZ]) round (\d+) rep (\d+) done", l)
    if m and prev is not None:
        t = secs(m.group(1)); d = (t - prev) % 86400; prev = t; t_last = m.group(1)
        if first: first = False   # the first run also pays the MANIFEST write, the verify hash and the lock: left out of the model
        else: per.setdefault((m.group(2), m.group(3)), []).append(d)
    m = re.match(r"(\d\d:\d\d:\d\d) sidecar heap ([AB]) (\w+) round (\d+) done", l)
    if m and prev is not None:
        t = secs(m.group(1)); side.append((m.group(2), (t - prev) % 86400)); prev = t; t_last = m.group(1)
chk, back = {}, {}
for f in sorted(glob.glob(f"{DRY}/ab/*.txt")):
    p = os.path.basename(f)[:-4].split("."); t = open(f, errors="replace").read()
    chk[tuple(p)] = bool(re.search(r"^CHECK ok " + p[0] + r"\s*$", t, re.M)); b = re.search(r"backend=(\w+)", t); back[tuple(p)] = b.group(1) if b else "?"
ok = sum(chk.values()); done = "quiet_build exit 0" in "\n".join(log) or "ALLDONE" in "\n".join(log) or "exit 0" in "\n".join(log[-5:])
bad_backend = sum(1 for k, b in back.items() if b != {"A": "native", "Z": "native", "B": "jvm"}[k[1]])
side_ok = len(glob.glob(f"{DRY}/side/heap.*.txt")); side_ck = sum(1 for f in glob.glob(f"{DRY}/side/heap.*.txt") if re.search(r"^CHECK ok d4\s*$", open(f, errors="replace").read(), re.M))
build_s = {}
if os.path.exists(MAN):
    for l in open(MAN):
        m = re.match(r"(d\d) \S+ \d+ build_s=(\d+)", l)
        if m: build_s[m.group(1)] = int(m.group(2))
d = ["## Dry run (untimed, no claims)", "",
     f"{mt} {t_first}-{t_last} through `quiet_build` (`NEED_GB=4 JOB_MEM_GB=6 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh`: cores 14,15, `NIGHT_DRY=1` (no gates, no cool-down), throwaway lock, `SCALE=50` (D1 2,000 documents, D2 20,000, D3 2,000 V / 10,000 E, D4 2,000 x 768-d + 2,000 documents), its own small templates built by the run (build seconds {build_s}), "
     f"`NROUNDS=1` (rounds 0..1), `REPS=3`, heap sweep in round 0), output in `dry/`, log in `dry.log` (quiet_build finished: {'yes' if done else 'NOT confirmed'}). **{ok} of {len(chk)} timed runs have `CHECK ok`** (expected {len(UNITS) * 3 * REPS * 2}: 5 units x 3 arms x 3 reps x 2 rounds); runs on the wrong backend: {bad_backend}; "
     f"heap-sweep runs with `CHECK ok`: {side_ck} of {side_ok} (expected {2 * HEAPS}; the dry shape is tiny, so every heap should pass). ab.py scores 0 clean pairs on a dry run (round 0 is dropped, one round is left): `score.py` ends WEAK, as intended. The numbers below are plumbing, never results.", "",
     "| unit | arm | median dry s per run | runs |", "|---|---|---|---|"]
for u in UNITS:
    for a in "ABZ": v = per.get((u, a), []); d.append(f"| {u} | {a} | {statistics.median(v):.1f} | {len(v)} |" if v else f"| {u} | {a} | - | 0 |")
d += ["", "Seconds per run are the gaps between the 'done' lines of `dry.log` (no gates, so back to back; the very first run is left out because it also pays the MANIFEST write and the verify hash).", ""]
e = ["## ESTIMATE (from the dry run)", ""]
fixed = {a: statistics.median(per[("d1", a)]) for a in "ABZ" if ("d1", a) in per}
if len(fixed) == 3 and all((u, a) in per for u in UNITS for a in "ABZ"):
    full = {(u, a): fixed[a] + SF * max(statistics.median(per[(u, a)]) - fixed[a], 0.0) for u in UNITS for a in "ABZ"}
    tim = REPS * sum(full.values()); gates = len(UNITS) * 3 * REPS * 30; rnd = tim + gates; rnd_c = tim + len(UNITS) * 3 * REPS * 120
    sidesec = SIDE * HEAPS * (full[("d4", "A")] + full[("d4", "B")]); build = SF * sum(build_s.values()) if build_s else float("nan")
    typ = (15 * rnd + sidesec + (build if build == build else 0)) / 3600; cap = (25 * rnd + sidesec + (build if build == build else 0)) / 3600; worst = (25 * rnd_c + sidesec) / 3600
    e += [f"Estimate: {typ:.1f} h typical (cap {cap:.1f} h). It is a model, not a measurement.", "",
          "Arithmetic: per arm FIXED = the median dry seconds of d1 (" + ", ".join(f"{a} {fixed[a]:.1f} s" for a in "ABZ") + "); a run at the full shape = FIXED + 50 x (dry seconds - FIXED). Seconds at the full shape per run (A / B / Z): " +
          "; ".join(f"{u} {full[(u, 'A')]:.0f} / {full[(u, 'B')]:.0f} / {full[(u, 'Z')]:.0f}" for u in UNITS) + f". Timed seconds per round = {REPS} reps x sum = {tim:.0f} s; plus {len(UNITS) * 3 * REPS} runs x 30 s gate/cool-down = {gates} s: round = {rnd:.0f} s = {rnd / 60:.1f} min. "
          f"Typical: rounds 0..12 (13) + 2 top-up rounds = 15 x {rnd / 60:.1f} min = {15 * rnd / 3600:.1f} h; sidecars (heap sweep, rounds < {SIDE}: {SIDE} x {HEAPS} heaps x (A + B d4 run)) = {sidesec / 60:.0f} min; template build (one-off, outside the rounds, {SF} x the dry build seconds {build_s}) = {build / 60 if build == build else float('nan'):.0f} min; "
          f"total {typ:.1f} h. Cap: rounds 0..24 (25) x {rnd / 60:.1f} min = {25 * rnd / 3600:.1f} h + sidecars + build = {cap:.1f} h; if every gate ran to its 120 s cool-down cap the cap would be {worst:.1f} h."]
else: e += ["Estimate: not computable yet (the dry run has not produced every unit and arm). Use the hand model above."]
rep = "\n".join(d) + "\n" + "\n".join(e) + "\n"
print(rep)
if "--write" in sys.argv:
    s = open(README).read()
    if "@@DRY@@" not in s or "@@ESTIMATE@@" not in s: sys.exit("markers @@DRY@@ / @@ESTIMATE@@ not found in " + README)
    s = s.replace("@@DRY@@", "\n".join(d)).replace("@@ESTIMATE@@", "\n".join(e)); open(README, "w").write(s); print("README updated")

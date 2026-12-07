#!/usr/bin/env python3
"""REMOVE WHEN: the concurrency-oltp-ab-laptop study is finished. dry_report.py [--write]: after the untimed dry run (dry.sh through quiet_build; dry.log, dry/) has finished, prints the README sections "Dry run" and "ESTIMATE" computed
from dry.log and dry/ab/*.txt; with --write it replaces the markers @@DRY@@ and @@ESTIMATE@@ in README.md. Options: --readme PATH, --log PATH, --dry PATH (tests use copies).
The dry run has no gates, so the seconds between two 'done' lines of dry.log are the seconds of one run (process start, setup, warm-up, window, checks, close). The estimate is a MODEL, not a measurement: per run, full seconds =
fixed (start + close: 0.7 s native, 2.5 s JVM, from the tiny smoke runs of 2026-10-26) + 10 x setup (the dry graph is 20,000 / 40,000, the full one 200,000 / 400,000) + the timed part (mixed 5 + 30 s, writers 5 + 20 s, oltp1: 10 x the dry loop wall:
2,000 -> 20,000 iterations); a round = the sum over 7 units x 3 arms + 21 x 30 s gate/cool-down; typical = 13 rounds + 4 top-up rounds, cap = rounds 0..30 with every gate at its 120 s cool-down cap."""
import os, re, statistics, sys, time
H = os.path.dirname(os.path.abspath(__file__))
def arg(n, d): return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
README, LOG, DRY = arg("--readme", f"{H}/README.md"), arg("--log", f"{H}/dry.log"), arg("--dry", f"{H}/dry")
WLS = ["oltp1", "mixed_r1", "mixed_r2", "mixed_r4", "writers_w1", "writers_w2", "writers_w4"]
log = open(LOG, errors="replace").read().splitlines(); mt = time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(LOG)))
def secs(s): h, m, x = map(int, s.split(":")); return h * 3600 + m * 60 + x
prev, per, t_first, t_last = None, {}, None, None
for l in log:
    m = re.match(r"(\d\d:\d\d:\d\d) dry run starts", l)
    if m: prev = secs(m.group(1)); t_first = m.group(1)
    m = re.match(r"(\d\d:\d\d:\d\d) (\w+) ([ABZ]) round (\d+) done", l)
    if m and prev is not None:
        t = secs(m.group(1)); d = (t - prev) % 86400; per[(m.group(2), m.group(3), int(m.group(4)))] = d; prev = t; t_last = m.group(1)
chk, info, wall = {}, {}, {}
for wl in WLS:
    for arm in "ABZ":
        for k in (0, 1):
            f = f"{DRY}/ab/{wl}.{arm}.{k}.txt"
            if not os.path.exists(f): continue
            t = open(f, errors="replace").read(); chk[(wl, arm, k)] = bool(re.search(r"^CHECK ok " + wl + r"\s*$", t, re.M))
            m = re.search(r"^INFO .*", t, re.M); info[(wl, arm, k)] = m.group(0) if m else ""
            m = re.search(r"^RESULT oltp_wall_s (\S+)", t, re.M)
            if m: wall[(arm, k)] = float(m.group(1))
ok = sum(chk.values()); done = "quiet_build exit 0" in "\n".join(log)
back = {(wl, arm): (re.search(r"backend=(\w+)", info.get((wl, arm, 1), "")) or [0, "?"])[1] for wl in WLS for arm in "ABZ"}
heap = sorted({(re.search(r"heap_max_mib=([\d.]+)", i) or [0, "?"])[1] for (wl, arm, k), i in info.items() if arm == "B"})
d = [f"## Dry run (untimed, no claims)", "",
     f"{mt} {t_first}-{t_last} through `quiet_build` (`NEED_GB=6 JOB_MEM_GB=9 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh`: cores 14,15, `NIGHT_DRY=1` (no gates, no cool-down), throwaway lock `~/build-scratch/concurrency-oltp-dry.lock`, `NROUNDS=1` (rounds 0..1), "
     f"shapes NV 20,000 / NE 40,000 / oltp1 2,000 iterations / warm-up 2 s / mixed window 6 s / writers window 5 s), output in `dry/`, log in `dry.log` (quiet_build exit status: {'0' if done else 'NOT 0 or not finished'}). "
     f"**{ok} of {len(WLS) * 6} timed runs have `CHECK ok`** (7 units x 3 arms x 2 rounds); backends: native for A and Z, jvm for B in {sum(1 for (wl, a), b in back.items() if (a == 'B') == (b == 'jvm') and b != '?')} of {len(back)} unit/arm cells; JVM maximum heap in the dry run {heap} MiB (the scope's memory limit x 50%; the night queue gets 50% of the RAM it sees and `score.py` checks that all kept runs agree). "
     "ab.py scores 0 clean pairs on a dry run (round 0 is dropped as warm-up, one round is left): `score.py` ends WEAK, as intended. Before the dry run, six single smoke runs (tiny shapes: NV 2,000, oltp1 300 iterations, windows 3 s) were made directly with `run_one.sh` on cores 14,15 on 2026-10-26 (A and B oltp1, A and B mixed_r2, A writers_w2, B writers_w4: all `CHECK ok`); they were made before the laptop scheduling rule that forbids runs outside `quiet_build` and no further ones were made.", "",
     "| unit | arm | round 0 s | round 1 s | CHECK ok (r0, r1) |", "|---|---|---|---|---|"]
for wl in WLS:
    for arm in "ABZ": d.append(f"| {wl} | {arm} | {per.get((wl, arm, 0), '-')} | {per.get((wl, arm, 1), '-')} | {chk.get((wl, arm, 0), '-')}, {chk.get((wl, arm, 1), '-')} |")
d += ["", "Seconds per run in the dry run are the gaps between the 'done' lines of `dry.log` (no gates, so back to back; the first run of a unit includes taking the lock). Dry-run sizes are 10x smaller than the full ones in setup and in the oltp1 loop; the windows are shorter (their dry-run values are fixed by `dry.sh`).", ""]
FIX = {"A": 0.7, "Z": 0.7, "B": 2.5}; full = {}
for wl in WLS:
    for arm in "ABZ":
        v = [per[(wl, arm, k)] for k in (0, 1) if (wl, arm, k) in per]
        if not v: continue
        dry_s = statistics.median(v); timed_dry = {"oltp1": wall.get((arm, 1), wall.get((arm, 0), 0.0)), "mixed": 2 + 6, "writers": 2 + 5}[wl.split("_")[0].replace("mixed", "mixed") if wl != "oltp1" else "oltp1"]
        setup = max(dry_s - timed_dry - FIX[arm], 0.0)
        tfull = {"oltp1": 10 * timed_dry, "mixed": 5 + 30, "writers": 5 + 20}[wl.split("_")[0] if wl != "oltp1" else "oltp1"]
        full[(wl, arm)] = FIX[arm] + 10 * setup + tfull
e = ["## ESTIMATE", ""]
if len(full) == len(WLS) * 3:
    unit = {wl: sum(full[(wl, a)] for a in "ABZ") for wl in WLS}; tim = sum(unit.values()); rnd_t = tim + 21 * 30; rnd_c = tim + 21 * 120
    typ, cap = 17 * rnd_t / 3600, 31 * rnd_c / 3600
    e += [f"Estimate: {typ:.1f} h typical (cap {cap:.1f} h). It is a model, not a measurement.", "",
          "Arithmetic: per-run seconds at the full shape = fixed start+close (0.7 s native, 2.5 s JVM, from the tiny smoke runs) + 10 x the dry run's setup seconds (graph 20,000 / 40,000 in the dry run, 200,000 / 400,000 in the full one) + the timed part "
          "(mixed 5 s warm-up + 30 s window, writers 5 + 20 s, oltp1: 10 x the dry loop wall, 2,000 -> 20,000 iterations). Seconds per unit (A + B + Z): " + ", ".join(f"{wl} {unit[wl]:.0f}" for wl in WLS) + f". Timed seconds per round {tim:.0f}; "
          f"plus 21 runs x 30 s gate/cool-down = {21 * 30} s: round = {rnd_t:.0f} s = {rnd_t / 60:.1f} min. Typical: rounds 0..12 (13) + 2 top-up pairs (4 rounds) = 17 rounds x {rnd_t / 60:.1f} min = {typ:.1f} h (the 28 gating figures include tails: more top-up is likely, up to the cap). "
          f"Cap: rounds 0..30 (31) with every one of the 21 gates at its 120 s cool-down cap: 31 x ({tim:.0f} + 21 x 120 = {rnd_c:.0f} s) = {cap:.1f} h; with 30 s gates 31 x {rnd_t / 60:.1f} min = {31 * rnd_t / 3600:.1f} h. Sidecars: none. The design is well under the ~20 h target because the units are fixed by the task (30 s window, 20,000 iterations) "
          "and the round rule is the shared one (13 rounds + top-up); a longer window or more rounds would be inflation, not a different question."]
else: e += ["Estimate: not computed (the dry run did not finish all 42 timed runs; rerun this script after it does)."]
out_dry, out_est = "\n".join(d), "\n".join(e)
print(out_dry); print(); print(out_est)
if "--write" in sys.argv:
    t = open(README).read()
    if "@@DRY@@" not in t or "@@ESTIMATE@@" not in t: sys.exit("markers @@DRY@@ / @@ESTIMATE@@ not found in README")
    open(README, "w").write(t.replace("@@DRY@@", out_dry).replace("@@ESTIMATE@@", out_est))

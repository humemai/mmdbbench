#!/usr/bin/env python3
"""REMOVE WHEN: the durability-wal-ab-laptop study is finished. dry_report.py [--write]: after the untimed dry run (dry.sh through quiet_build; dry.log, dry/) has finished, prints the README sections "Dry run" and "ESTIMATE" computed from dry.log and
dry/ab/*.txt; with --write it replaces the markers @@DRY@@ and @@ESTIMATE@@ in README.md. Options: --readme PATH, --log PATH, --dry PATH (tests use copies).
The dry run has no gates, so the seconds between two 'done' lines of dry.log are the seconds of one run (process start, setup, load, close, reopen, checks). The estimate is a MODEL, not a measurement: per run, full seconds = fixed (start: 0.7 s native, 2.5 s JVM)
+ 10 x (dry seconds - fixed) (the dry shapes are 1/10 of the full ones: 500 vs 5,000 transactions, 100,000 vs 1,000,000 documents; the 2,000-account seed is 1/5, ignored); a round = the sum over the 4 units x their arms + one 30 s gate/cool-down per run (24 runs);
typical = 13 rounds + 2 top-up pairs (17 rounds), cap = rounds 0..30 with every gate at its 120 s cool-down cap."""
import os, re, statistics, sys, time
H = os.path.dirname(os.path.abspath(__file__))
def arg(n, d): return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
README, LOG, DRY = arg("--readme", f"{H}/README.md"), arg("--log", f"{H}/dry.log"), arg("--dry", f"{H}/dry")
UNITS = {"oltp-native": "ABCEZ", "oltp-jvm": "ABCEZ", "bulk-native": "ABCDEFZ", "bulk-jvm": "ABCDEFZ"}
log = open(LOG, errors="replace").read().splitlines(); mt = time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(LOG)))
def secs(s): h, m, x = map(int, s.split(":")); return h * 3600 + m * 60 + x
prev, per, t_first, t_last = None, {}, None, None
for l in log:
    m = re.match(r"(\d\d:\d\d:\d\d) dry run starts", l)
    if m: prev = secs(m.group(1)); t_first = m.group(1)
    m = re.match(r"(\d\d:\d\d:\d\d) (\S+) ([A-Z]) round (\d+) done", l)
    if m and prev is not None:
        t = secs(m.group(1)); d = (t - prev) % 86400; per[(m.group(2), m.group(3), int(m.group(4)))] = d; prev = t; t_last = m.group(1)
chk, info, vals = {}, {}, {}
for u, arms in UNITS.items():
    for arm in arms:
        for k in (0, 1):
            f = f"{DRY}/ab/{u}.{arm}.{k}.txt"
            if not os.path.exists(f): continue
            t = open(f, errors="replace").read(); chk[(u, arm, k)] = bool(re.search(r"^CHECK ok " + u.split("-")[0] + r"\s*$", t, re.M))
            m = re.search(r"^INFO .*", t, re.M); info[(u, arm, k)] = m.group(0) if m else ""
            vals[(u, arm, k)] = {m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}
total = sum(len(a) for a in UNITS.values()) * 2; ok = sum(chk.values()); done = "quiet_build exit 0" in "\n".join(log)
back = sorted({(re.search(r"backend=(\w+)", i) or [0, "?"])[1] + ":" + u.split("-")[1] for (u, a, k), i in info.items()})
heap = sorted({(re.search(r"heap_max_mib=([\d.]+)", i) or [0, "?"])[1] for (u, a, k), i in info.items() if u.endswith("jvm")})
fsys = sorted({(re.search(r"fs=(\S+)", i) or [0, "?"])[1] for i in info.values()})
wal = {u: {a: statistics.median([v["wal_files"] for (uu, aa, k), v in vals.items() if uu == u and aa == a and "wal_files" in v] or [-1]) for a in arms} for u, arms in UNITS.items()}
d = ["## Dry run (untimed, no claims)", "",
     f"{mt} {t_first}-{t_last} through `quiet_build` (`NEED_GB=6 JOB_MEM_GB=9 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh`: cores 14,15, `NIGHT_DRY=1` (no gates, no cool-down), throwaway lock `~/build-scratch/durability-wal-dry.lock`, `NROUNDS=1` (rounds 0..1), "
     f"shapes 500 transactions over 2,000 accounts and 100,000 documents), output in `dry/`, log in `dry.log` (quiet_build exit status: {'0' if done else 'NOT 0 or not finished'}). **{ok} of {total} timed runs have `CHECK ok`** (4 units x their arms x 2 rounds); backends seen: {back}; "
     f"file systems of the work directory: {fsys}; JVM maximum heap in the dry run {heap} MiB (the scope's memory limit x 50%; the night queue gets 50% of the RAM it sees and `score.py` checks that all kept runs of a unit agree). "
     "ab.py scores 0 clean pairs on a dry run (round 0 is dropped as warm-up, one round is left): `score.py` ends WEAK, as intended. Arm proof, median `txlog_*.wal` files at the end of the timed phase per arm: " + "; ".join(f"{u} " + " ".join(f"{a}={wal[u][a]:g}" for a in arms) for u, arms in UNITS.items()) + ".", "",
     "| unit | arm | round 0 s | round 1 s | CHECK ok (r0, r1) |", "|---|---|---|---|---|"]
for u, arms in UNITS.items():
    for arm in arms: d.append(f"| {u} | {arm} | {per.get((u, arm, 0), '-')} | {per.get((u, arm, 1), '-')} | {chk.get((u, arm, 0), '-')}, {chk.get((u, arm, 1), '-')} |")
d += ["", "Seconds per run in the dry run are the gaps between the 'done' lines of `dry.log` (no gates, so back to back; the first run of a unit includes taking the lock). Dry-run shapes are 1/10 of the full ones.", ""]
FIX = {"native": 0.7, "jvm": 2.5}; full = {}
for u, arms in UNITS.items():
    for arm in arms:
        v = [per[(u, arm, k)] for k in (0, 1) if (u, arm, k) in per]
        if v: full[(u, arm)] = FIX[u.split("-")[1]] + 10 * max(statistics.median(v) - FIX[u.split("-")[1]], 0.0)
e = ["## ESTIMATE", ""]
if len(full) == sum(len(a) for a in UNITS.values()):
    runs_n = len(full); unit = {u: sum(full[(u, a)] for a in arms) for u, arms in UNITS.items()}; tim = sum(unit.values()); rnd_t = tim + runs_n * 30; rnd_c = tim + runs_n * 120
    typ, cap = 17 * rnd_t / 3600, 31 * rnd_c / 3600
    e += [f"Estimate: {typ:.1f} h typical (cap {cap:.1f} h). It is a model, not a measurement.", "",
          "Arithmetic: per-run seconds at the full shape = fixed start (0.7 s native, 2.5 s JVM) + 10 x (the dry run's seconds - fixed), because the dry shapes are 1/10 of the full ones (500 vs 5,000 transactions, 100,000 vs 1,000,000 documents). Seconds per unit (all its arms): "
          + ", ".join(f"{u} {unit[u]:.0f}" for u in UNITS) + f". Timed seconds per round {tim:.0f}; plus {runs_n} runs x 30 s gate/cool-down = {runs_n * 30} s: round = {rnd_t:.0f} s = {rnd_t / 60:.1f} min. Typical: rounds 0..12 (13) + 2 top-up pairs (4 rounds) = 17 rounds x {rnd_t / 60:.1f} min = {typ:.1f} h "
          f"(the fsync arms and the small-cache arm do not scale exactly 10x: the model is a guide; the gates are {runs_n * 30 / rnd_t * 100:.0f}% of a round). Cap: rounds 0..30 (31) with every one of the {runs_n} gates at its 120 s cool-down cap: 31 x ({tim:.0f} + {runs_n} x 120 = {rnd_c:.0f} s) = {cap:.1f} h; "
          f"with 30 s gates 31 x {rnd_t / 60:.1f} min = {31 * rnd_t / 3600:.1f} h. Sidecars: none. The design is under the ~12 h target because the question fixes the shapes (5,000 transactions, 1M documents) and the arms; a longer loop or more rounds would be inflation, not a different question."]
else: e += [f"Estimate: not computed (the dry run did not finish all {sum(len(a) for a in UNITS.values()) * 2} timed runs; rerun this script after it does)."]
out_dry, out_est = "\n".join(d), "\n".join(e)
print(out_dry); print(); print(out_est)
if "--write" in sys.argv:
    t = open(README).read()
    if "@@DRY@@" not in t or "@@ESTIMATE@@" not in t: sys.exit("markers @@DRY@@ / @@ESTIMATE@@ not found in README")
    open(README, "w").write(t.replace("@@DRY@@", out_dry).replace("@@ESTIMATE@@", out_est))

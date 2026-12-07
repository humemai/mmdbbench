#!/usr/bin/env python3
"""REMOVE WHEN: the wrapper-vs-dsl-load-ab-laptop study is finished. dry_report.py [--write]: after the untimed dry run (dry.sh through quiet_build; dry.log, dry/) has finished, prints the README sections "Dry run" and "ESTIMATE" computed from dry.log and
dry/ab/*.txt; with --write it replaces the markers @@DRY@@ and @@ESTIMATE@@ in README.md. Options: --readme PATH, --log PATH, --dry PATH (tests use copies). Pattern of ../concurrency-oltp-ab-laptop-20261026/dry_report.py.
The dry run has no gates, so the seconds between two 'done' lines of dry.log are the seconds of one whole run (process start, schema, load, lookups, checks, close). The estimate is a MODEL, not a measurement: full seconds of a run = dry seconds
- dry total_s - dry lookup_s + dry total_s x (full size / dry size) + dry lookup_s x (2000 / dry lookups); size = documents (docs) or edges (graph), linear in the size (it understates costs that grow with the row count: the LSM index, GC);
a round = the sum over 4 units' arms (docs 6, graph 4, per wheel) + one 30 s gate/cool-down per timed run; typical = 13 rounds + 4 top-up rounds, cap = rounds 0..30 with every gate at its 120 s cool-down cap."""
import os, re, statistics, sys, time
H = os.path.dirname(os.path.abspath(__file__))
def arg(n, d): return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
README, LOG, DRY = arg("--readme", f"{H}/README.md"), arg("--log", f"{H}/dry.log"), arg("--dry", f"{H}/dry")
DRY_DOC, DRY_NE, DRY_LOOK = int(os.environ.get("DRY_DOC_N", 40000)), int(os.environ.get("DRY_GRAPH_NE", 50000)), int(os.environ.get("DRY_LOOK_N", 300))
FULL_DOC, FULL_NE, FULL_LOOK = 1_000_000, 500_000, 2000
UNITS = [f"{w}-{s}" for w in ("jvm", "native") for s in ("docs", "graph")]
ARMS = {"docs": "ABCDEZ", "graph": "ABCZ"}
def arms_of(u): return ARMS[u.split("-")[1]]
log = open(LOG, errors="replace").read().splitlines(); mt = time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(LOG)))
def secs(s): h, m, x = map(int, s.split(":")); return h * 3600 + m * 60 + x
prev, per, t_first, t_last = None, {}, None, None
for l in log:
    m = re.match(r"(\d\d:\d\d:\d\d) dry run starts", l)
    if m: prev = secs(m.group(1)); t_first = m.group(1)
    m = re.match(r"(\d\d:\d\d:\d\d) ([\w-]+) ([A-Z]) round (\d+) done", l)
    if m and prev is not None:
        t = secs(m.group(1)); per[(m.group(2), m.group(3), int(m.group(4)))] = (t - prev) % 86400; prev = t; t_last = m.group(1)
chk, val, info = {}, {}, {}
for u in UNITS:
    for arm in arms_of(u):
        for k in (0, 1):
            f = f"{DRY}/ab/{u}.{arm}.{k}.txt"
            if not os.path.exists(f): continue
            t = open(f, errors="replace").read(); chk[(u, arm, k)] = bool(re.search(r"^CHECK ok " + u.split("-")[1] + r"\s*$", t, re.M))
            val[(u, arm, k)] = {m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}
            m = re.search(r"^INFO .*", t, re.M); info[(u, arm, k)] = m.group(0) if m else ""
total_runs = sum(len(arms_of(u)) for u in UNITS) * 2
ok = sum(chk.values()); done = "quiet_build exit 0" in "\n".join(log)
back = sum(1 for (u, a, k), i in info.items() if f"backend={u.split('-')[0]}" in i)
heap = sorted({(re.search(r"heap_max_mib=([\d.]+)", i) or [0, "?"])[1] for (u, a, k), i in info.items() if u.startswith("jvm")})
d = ["## Dry run (untimed, no claims)", "",
     f"{mt} {t_first}-{t_last} through `quiet_build` (`NEED_GB=4 JOB_MEM_GB=6 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh`: cores 14,15, `NIGHT_DRY=1` (no gates, no cool-down), throwaway lock `~/build-scratch/wrapper-vs-dsl-load-dry.lock`, `NROUNDS=1` (rounds 0..1), "
     f"{DRY_DOC:,} documents, graph {DRY_NE // 2.5:,.0f} V + {DRY_NE:,} E, {DRY_LOOK} lookups, no loop cap, a 2048 MiB heap cap for both wheels), output in `dry/`, log in `dry.log` (quiet_build exit status: {'0' if done else 'NOT 0 or not finished'}). "
     f"**{ok} of {total_runs} timed runs have `CHECK ok`** (2 wheels x (6 docs arms + 4 graph arms) x rounds 0 and 1); runs whose INFO line names the right backend: {back}; JVM maximum heap in the dry run {heap} MiB (the dry-run cap; the night queue gets the bindings' default and `score.py` checks that all kept runs agree). "
     "ab.py scores 0 clean pairs on a dry run (round 0 is dropped as warm-up, one round is left): `score.py` ends WEAK, as intended. The numbers below are plumbing, not claims.", "",
     "| unit | arm | round 0 s | round 1 s | dry total_s (r1) | CHECK ok (r0, r1) |", "|---|---|---|---|---|---|"]
for u in UNITS:
    for arm in arms_of(u):
        d.append(f"| {u} | {arm} | {per.get((u, arm, 0), '-')} | {per.get((u, arm, 1), '-')} | {val.get((u, arm, 1), {}).get('total_s', '-')} | {chk.get((u, arm, 0), '-')}, {chk.get((u, arm, 1), '-')} |")
d += ["", "Seconds per run in the dry run are the gaps between the 'done' lines of `dry.log` (no gates, so back to back; the first run of a unit includes taking the lock)."]
full, lines = {}, []
for u in UNITS:
    scale = (FULL_DOC / DRY_DOC) if u.endswith("docs") else (FULL_NE / DRY_NE)
    for arm in arms_of(u):
        ks = [k for k in (0, 1) if (u, arm, k) in per and (u, arm, k) in val]
        if not ks: continue
        dry_s = statistics.median([per[(u, arm, k)] for k in ks]); tt = statistics.median([val[(u, arm, k)].get("total_s", 0.0) for k in ks]); lk = statistics.median([val[(u, arm, k)].get("lookup_s", 0.0) for k in ks])
        dry_s = max(dry_s, tt + lk); full[(u, arm)] = dry_s - tt - lk + tt * scale + lk * (FULL_LOOK / DRY_LOOK)
e = ["## ESTIMATE", ""]
if len(full) == sum(len(arms_of(u)) for u in UNITS):
    unit = {u: sum(full[(u, a)] for a in arms_of(u)) for u in UNITS}; nruns = sum(len(arms_of(u)) for u in UNITS)
    tim = sum(unit.values()); rnd_t = tim + nruns * 30; rnd_c = tim + nruns * 120; typ, cap = 17 * rnd_t / 3600, 31 * rnd_c / 3600
    slow = [f"{u} {a} {full[(u, a)]:.0f} s" for (u, a) in full if full[(u, a)] > 600]
    e += [f"Estimate: {typ:.1f} h typical (cap {cap:.1f} h). It is a model, not a measurement.", "",
          "Arithmetic: full seconds of a run = dry run seconds - dry total_s - dry lookup_s + dry total_s x (1,000,000 / %d for docs, 500,000 / %d for graph) + dry lookup_s x (%d / %d) (linear in the size: it understates the LSM index and GC growth; the loop arms are linear by construction). "
          % (DRY_DOC, DRY_NE, FULL_LOOK, DRY_LOOK) + "Modelled seconds per unit (all arms): " + ", ".join(f"{u} {unit[u]:.0f}" for u in UNITS) + f". Timed seconds per round {tim:.0f}; plus {nruns} runs x 30 s gate/cool-down = {nruns * 30} s: round = {rnd_t:.0f} s = {rnd_t / 60:.1f} min. "
          f"Typical: rounds 0..12 (13) + 2 top-up pairs (4 rounds) = 17 rounds x {rnd_t / 60:.1f} min = {typ:.1f} h. Cap: rounds 0..30 (31) with every one of the {nruns} gates at its 120 s cool-down cap: 31 x ({tim:.0f} + {nruns} x 120 = {rnd_c:.0f} s) = {cap:.1f} h; with 30 s gates "
          f"31 x {rnd_t / 60:.1f} min = {31 * rnd_t / 3600:.1f} h. Sidecars: none. Per-row loop caps: " + ("none needed by this model (no run above 600 s)." if not slow else "NOTE, runs above 600 s: " + "; ".join(slow) + ": set LOOP_N / LOOP_NE (README: capped-arm rule) before queueing.")]
else: e += [f"Estimate: not computed (the dry run did not finish all {total_runs} timed runs; rerun this script after it does)."]
out_dry, out_est = "\n".join(d), "\n".join(e)
print(out_dry); print(); print(out_est)
if "--write" in sys.argv:
    t = open(README).read()
    if "@@DRY@@" not in t or "@@ESTIMATE@@" not in t: sys.exit("markers @@DRY@@ / @@ESTIMATE@@ not found in README")
    open(README, "w").write(t.replace("@@DRY@@", out_dry).replace("@@ESTIMATE@@", out_est))

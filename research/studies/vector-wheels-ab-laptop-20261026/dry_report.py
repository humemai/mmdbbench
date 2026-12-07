#!/usr/bin/env python3
"""REMOVE WHEN: the vector-wheels-ab-laptop study is finished. dry_report.py [--write]: after the untimed dry run (dry.sh through quiet_build; dry.log, dry/, dry-full/) has finished, prints the README sections "Dry run" and "ESTIMATE" computed from
dry.log and dry/ab/*.txt, dry-full/ab/*.txt; with --write it replaces the markers @@DRY@@ and @@ESTIMATE@@ in README.md. Options: --readme PATH, --log PATH, --dry PATH, --full PATH (tests use copies).
The dry run has no gates, so the seconds between two 'done' lines of dry.log are the seconds of one run (process start, load, build, warm-up, four timed blocks, recall, checks, close; the first run of a phase also includes prep.sh and the uv start).
Phase 2 runs the FULL shape (round 0), so its per-run seconds ARE the full-shape seconds (no scaling). The estimate is a MODEL built from them, not a measurement of the queue run: a round = sum over the units of the four arms' seconds + 30 s of gate/cool-down
per timed run; typical = rounds 0..12 (13) + 2 top-up pairs (4 rounds) = 17 rounds, cap = rounds 0..20 (21, MAXR default 20) with every gate at its 120 s cool-down cap."""
import os, re, statistics, sys, time
H = os.path.dirname(os.path.abspath(__file__))
def arg(n, d): return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
README, LOG, DRY, FULL = arg("--readme", f"{H}/README.md"), arg("--log", f"{H}/dry.log"), arg("--dry", f"{H}/dry"), arg("--full", f"{H}/dry-full")
UNITS = ["vec128", "vec768", "vec1536"]; ARMS = "ABZH"
log = open(LOG, errors="replace").read().splitlines(); mt = time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(LOG)))
def secs(s): h, m, x = map(int, s.split(":")); return h * 3600 + m * 60 + x
phase, prev, per, t_first, t_last = 0, None, {}, None, None
for l in log:
    m = re.match(r"(\d\d:\d\d:\d\d) phase (\d) starts", l)
    if m: phase = int(m.group(2)); prev = secs(m.group(1)); t_first = t_first or m.group(1)
    m = re.match(r"(\d\d:\d\d:\d\d) (\w+) ([ABZH]) round (\d+) done", l)
    if m and prev is not None:
        t = secs(m.group(1)); per[(phase, m.group(2), m.group(3), int(m.group(4)))] = (t - prev) % 86400; prev = t; t_last = m.group(1)
def scan(dirname, ks):
    chk, info, rec = {}, {}, {}
    for u in UNITS:
        for a in ARMS:
            for k in ks:
                f = f"{dirname}/ab/{u}.{a}.{k}.txt"
                if not os.path.exists(f): continue
                t = open(f, errors="replace").read(); chk[(u, a, k)] = bool(re.search(r"^CHECK ok " + u + r"\s*$", t, re.M))
                m = re.search(r"^INFO .*", t, re.M); info[(u, a, k)] = m.group(0) if m else ""
                rec[(u, a, k)] = {x.group(1): float(x.group(2)) for x in re.finditer(r"^RESULT (recall10_\w+) (\S+)", t, re.M)}
    return chk, info, rec
c1, i1, r1 = scan(DRY, (0, 1)); c2, i2, r2 = scan(FULL, (0,))
done = "dry.sh finished" in "\n".join(log)
back = lambda info: sum(1 for (u, a, k), i in info.items() if re.search(r"backend=(\w+) want=(\w+)", i) and re.search(r"backend=(\w+) want=(\w+)", i).group(1) == re.search(r"backend=(\w+) want=(\w+)", i).group(2))
heap = sorted({(re.search(r"heap_max_mib=([\d.]+)", i) or [0, "?"])[1] + ("/B" if a == "B" else "/N") for (u, a, k), i in list(i1.items()) + list(i2.items())})
d = ["## Dry run (untimed, no claims)", "",
     f"{mt} {t_first}-{t_last} through `quiet_build` (`NEED_GB=8 JOB_MEM_GB=12 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh > dry.log 2>&1`: cores 14,15, `NIGHT_DRY=1` (no gates, no cool-down), throwaway lock `~/build-scratch/vector-wheels-dry.lock`, "
     f"equal explicit 5 GiB heaps (`EXTRA_JVM`, `EXTRA_NATIVE`; dry runs only), phase 1 = every unit at SCALE=20 (N and query counts / 20, same dimensions), rounds 0..1 = {len(UNITS) * 8} runs; phase 2 = every unit at the FULL shape, round 0 = {len(UNITS) * 4} runs), "
     f"output in `dry/` and `dry-full/`, log in `dry.log` (dry.sh finished: {'yes' if done else 'NO or not finished'}). **Phase 1: {sum(c1.values())} of {len(UNITS) * 8} runs have `CHECK ok`; phase 2: {sum(c2.values())} of {len(UNITS) * 4}.** "
     f"Backend matches the arm in {back(i1) + back(i2)} of {len(i1) + len(i2)} runs; maximum heaps seen (MiB/B = JVM, /N = native): {', '.join(heap) or 'none'}. ab.py scores 0 clean pairs on a dry run (round 0 is dropped as warm-up): `score.py` ends WEAK, as intended. "
     "`data.sha256` (the two SIFT files) was written by this dry run.", "",
     "| unit | arm | phase 1 round 0 s | phase 1 round 1 s | phase 2 (full shape) s | CHECK ok (p1 r0, p1 r1, p2) | recall10 fn def / fn safe / sql def / sql safe (p2, plumbing values, not claims) |", "|---|---|---|---|---|---|---|"]
for u in UNITS:
    for a in ARMS:
        r = r2.get((u, a, 0), {}); rs = " / ".join(f"{r.get('recall10_' + m, float('nan')):.3f}" for m in ("fn_def", "fn_safe", "sql_def", "sql_safe")) if r else "-"
        d.append(f"| {u} | {a} | {per.get((1, u, a, 0), '-')} | {per.get((1, u, a, 1), '-')} | {per.get((2, u, a, 0), '-')} | {c1.get((u, a, 0), '-')}, {c1.get((u, a, 1), '-')}, {c2.get((u, a, 0), '-')} | {rs} |")
d += ["", "Seconds per run are the gaps between the 'done' lines of `dry.log` (no gates, so back to back; the first run of a phase includes prep.sh and the uv start; phase 2 = full-shape seconds). Numbers other than seconds and the CHECK counts are not reported from a dry run.", ""]
e = ["## ESTIMATE", ""]
full = {(u, a): per[(2, u, a, 0)] for u in UNITS for a in ARMS if (2, u, a, 0) in per}
if len(full) == len(UNITS) * 4:
    unit = {u: sum(full[(u, a)] for a in ARMS) for u in UNITS}; tim = sum(unit.values()); nr = len(UNITS) * 4
    rnd, rnd_c = tim + nr * 30, tim + nr * 120; typ, cap = 17 * rnd / 3600, 21 * rnd_c / 3600
    e += [f"Estimate: {typ:.1f} h typical (cap {cap:.1f} h). It is a model, not a measurement.", "",
          "Arithmetic: per-run seconds are the dry run's FULL-shape seconds (phase 2, round 0; the first run of the phase also carries the uv start). Seconds per unit (A + B + Z + H): " + ", ".join(f"{u} {unit[u]:.0f}" for u in UNITS) + f". Timed seconds per round {tim:.0f}; "
          f"plus {nr} runs x 30 s gate/cool-down = {nr * 30} s: round = {rnd:.0f} s = {rnd / 60:.1f} min. Typical: rounds 0..12 (13) + 2 top-up pairs (4 rounds) = 17 rounds x {rnd / 60:.1f} min = {typ:.1f} h. "
          f"Cap: rounds 0..20 (21, MAXR default 20) with every one of the {nr} gates at its 120 s cool-down cap: 21 x ({tim:.0f} + {nr} x 120 = {rnd_c:.0f} s) = {cap:.1f} h. Sidecars: none. A queue run sees the wheels' default 50% heaps (about 15.5 GiB) instead of the dry run's 5 GiB, which only matters if the dry run was heap-bound."]
else: e += ["Estimate: not computed (the dry run's phase 2 did not finish all 16 full-shape runs; rerun this script after it does). The README's hand model stands until then."]
out_dry, out_est = "\n".join(d), "\n".join(e)
print(out_dry); print(); print(out_est)
if "--write" in sys.argv:
    t = open(README).read()
    if "@@DRY@@" not in t or "@@ESTIMATE@@" not in t: sys.exit("markers @@DRY@@ / @@ESTIMATE@@ not found in README")
    open(README, "w").write(t.replace("@@DRY@@", out_dry).replace("@@ESTIMATE@@", out_est))

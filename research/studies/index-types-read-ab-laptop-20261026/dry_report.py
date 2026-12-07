#!/usr/bin/env python3
"""REMOVE WHEN: the index-types-read-ab-laptop study is finished. dry_report.py [--write]: after the untimed dry run (dry.sh through quiet_build; dry.log, dry/) has finished, prints the README sections "Dry run" and "ESTIMATE" computed from dry.log and dry/ab/*.txt;
with --write it replaces the markers @@DRY@@ and @@ESTIMATE@@ in README.md. Options: --readme PATH, --log PATH, --dry PATH, --n-dry N (default 20000), --n-full N (default 1000000); tests use copies.
The dry run has no gates, so the seconds between two 'done' lines of dry.log are the seconds of one run (copy + sync, process start, open, verifying calls, warm-ups, windows, close). The ESTIMATE is a MODEL, not a measurement. Per run at the full shape:
fixed = (dry seconds of the run - the run's query_s) + copy of the full database (db_bytes x n_full/n_dry at 400 MB/s, an assumption) ; queries = for every shape the 3 verifying calls + the warm-up + the timed window, from the dry per-query time (x n_full/n_dry
for a shape whose plan is a scan in that arm, x1 for an index shape), the full repetition counts and windows of read_ab.py (SHAPES below must mirror it); + 30 s gate/cool-down per timed run. Template build: the dry build seconds x n_full/n_dry (above a 4 s start cost), 12 templates, once."""
import json, math, os, re, statistics, sys, time
H = os.path.dirname(os.path.abspath(__file__))
def arg(n, d): return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
README, LOG, DRY = arg("--readme", f"{H}/README.md"), arg("--log", f"{H}/dry.log"), arg("--dry", f"{H}/dry")
ND, NF = int(arg("--n-dry", 20000)), int(arg("--n-full", 1000000)); SCALE = NF / ND
# name: (warm, reps, tmax_s, plan key or None = never a scan)
SHAPES = {"pt_int_lbk": (1000, 10000, 6, "pt_int_sql"), "pt_int_sql": (1000, 10000, 6, "pt_int_sql"), "pt_str_lbk": (1000, 10000, 6, "pt_str_sql"), "pt_str_sql": (1000, 10000, 6, "pt_str_sql"), "miss_int_lbk": (1000, 10000, 6, "pt_int_sql"),
          "miss_int_sql": (1000, 10000, 6, "pt_int_sql"), "exists_int": (1000, 10000, 6, "pt_int_sql"), "in_int": (5, 60, 6, "in_int"), "in_str": (5, 60, 6, "pt_str_sql"), "range_int": (5, 100, 8, "range_int"), "order_asc": (5, 200, 8, "order_asc"),
          "order_desc": (5, 200, 8, "order_asc"), "like_str": (3, 30, 8, "like_str"), "range_str": (3, 30, 8, "range_str"), "grp_eq": (5, 50, 6, "grp_eq"), "grp_count": (5, 500, 6, "grp_eq"), "ins_new": (20, 300, 6, None), "dup": (20, 300, 6, None), "dupacc": (20, 300, 6, None)}
log = open(LOG, errors="replace").read().splitlines(); mt = time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(LOG)))
def secs(s): h, m, x = map(int, s.split(":")); return h * 3600 + m * 60 + x
prev, per, tpl, t_first, t_last = None, {}, {}, None, None
for l in log:
    m = re.match(r"(\d\d:\d\d:\d\d) dry run starts", l)
    if m: prev = secs(m.group(1)); t_first = m.group(1)
    m = re.match(r"(\d\d:\d\d:\d\d) template (\w+)-(\w) built in (\d+) s", l)
    if m and prev is not None: tpl[(m.group(2), m.group(3))] = int(m.group(4)); prev = secs(m.group(1))
    m = re.match(r"(\d\d:\d\d:\d\d) (\w+) ([A-Z]) round (\d+) done", l)
    if m and prev is not None:
        t = secs(m.group(1)); per[(m.group(2), m.group(3), int(m.group(4)))] = (t - prev) % 86400; prev = t; t_last = m.group(1)
chk, txt = {}, {}
for w in ("jvm", "native"):
    for arm in "ABCDEFZ":
        for k in (0, 1):
            f = f"{DRY}/ab/{w}.{arm}.{k}.txt"
            if os.path.exists(f):
                t = open(f, errors="replace").read(); txt[(w, arm, k)] = t; chk[(w, arm, k)] = bool(re.search(r"^CHECK ok read\s*$", t, re.M))
ok = sum(chk.values()); done = "quiet_build exit 0" in "\n".join(log)
def res(t, name): m = re.search(r"^RESULT " + name + r" (\S+)", t, re.M); return float(m.group(1)) if m else None
backs = sorted({(w, (re.search(r"backend=(\w+)", t) or [0, "?"])[1]) for (w, a, k), t in txt.items()}); heap = sorted({(re.search(r"heap_max_mib=([\d.]+)", t) or [0, "?"])[1] for (w, a, k), t in txt.items() if w == "jvm"})
d = ["## Dry run (untimed, no claims)", "",
     f"{mt} {t_first}-{t_last} through `quiet_build` (`NEED_GB=6 JOB_MEM_GB=8 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh > dry.log 2>&1`: cores 14,15, `NIGHT_DRY=1` (no gates, no cool-down), throwaway lock `~/build-scratch/index-types-read-dry.lock`, `NROUNDS=1` (rounds 0..1), "
     f"N = {ND:,} documents per template (the 12 templates were built first), `READ_QUICK=1` (1/20 of the repetitions, short windows), a 2048 MiB heap cap for both wheels (`DRY_HEAP_MB`)), output in `dry/`, log in `dry.log` (quiet_build exit status: {'0' if done else 'NOT 0 or not finished'}). "
     f"**{ok} of 28 timed runs have `CHECK ok`** (2 wheels x 7 arms x rounds 0 and 1); backends seen: {backs}; JVM maximum heap in the dry run {heap} MiB. ab.py scores 0 clean pairs on a dry run (round 0 is dropped as warm-up, one round is left): `score.py` ends WEAK, as intended. "
     f"Templates built: {len(tpl)} of 12 (seconds in the dry run: " + ", ".join(f"{w}-{k} {s}" for (w, k), s in sorted(tpl.items())) + ").", "",
     "| wheel | arm | round 0 s | round 1 s | CHECK ok (r0, r1) | ran / refused shapes (r1) | dup behaviour |", "|---|---|---|---|---|---|---|"]
for w in ("jvm", "native"):
    for arm in "ABCDEFZ":
        t = txt.get((w, arm, 1), ""); oc = re.search(r"outcomes=(\{.*?\}) nq=", t); outc = json.loads(oc.group(1)) if oc else {}
        de = re.search(r"dup_error=(.*?) grp_index=", t); refused = [f"{n}:{v}" for n, v in outc.items() if v != "ran"]
        d.append(f"| {w} | {arm} | {per.get((w, arm, 0), '-')} | {per.get((w, arm, 1), '-')} | {chk.get((w, arm, 0), '-')}, {chk.get((w, arm, 1), '-')} | {len(outc) - len(refused)} ran" + (f"; refused {refused}" if refused else "") + f" | {de.group(1)[:70] if de else '-'} |")
d += ["", "Seconds per run in the dry run are the gaps between the 'done' lines of `dry.log` (no gates, so back to back; the first run includes taking the lock). The dry run shows the plumbing, never a speed.", ""]
def run_full(w, arm, k):
    t = txt.get((w, arm, k)); s = per.get((w, arm, k))
    if t is None or s is None: return None
    q = res(t, "query_s") or 0.0; dbb = res(t, "db_bytes") or 0.0; fixed = max(s - q, 0.0) + dbb * SCALE / 400e6
    plans = {m.group(1): int(m.group(2)) for m in re.finditer(r"^PLAN (\w+) index=(\d)", t, re.M)}; outc = json.loads(re.search(r"outcomes=(\{.*?\}) nq=", t).group(1)) if re.search(r"outcomes=(\{.*?\}) nq=", t) else {}
    total = fixed
    for name, (warm, reps, tmax, pk) in SHAPES.items():
        us = res(t, name + "_us")
        if us is None or outc.get(name) != "ran": continue
        tq = us * 1e-6 * (SCALE if (pk is not None and plans.get(pk) == 0) else 1.0)
        n = min(reps, max(3, math.ceil(tmax / tq))) if tq > 0 else reps
        total += 3 * tq + min(warm * tq, max(2.0, tq)) + n * tq
    return total
e = ["## ESTIMATE", ""]
full = {(w, a): run_full(w, a, 1) for w in ("jvm", "native") for a in "ABCDEFZ"}
if all(v is not None for v in full.values()) and len(tpl) == 12:
    unit = {w: sum(full[(w, a)] + 30 for a in "ABCDEFZ") for w in ("jvm", "native")}; rnd = sum(unit.values()); tb = sum(4 + max(s - 4, 0) * SCALE for s in tpl.values())
    typ, cap = (tb + 15 * rnd) / 3600, (tb + 25 * rnd) / 3600
    e += [f"Estimate: {typ:.1f} h typical (cap {cap:.1f} h). It is a model, not a measurement.", "",
          f"Arithmetic: per-run full seconds = (dry run seconds - dry query seconds) + copy of the full database (dry db bytes x {SCALE:.0f} at 400 MB/s, an assumption) + the queries of read_ab.py at the full repetition counts (3 verifying calls + warm-up + timed window per shape; "
          f"dry per-query time x {SCALE:.0f} for a shape whose plan is a scan in that arm, x1 for an index shape), + 30 s gate/cool-down per timed run. Seconds per unit (7 arms, gates included): " + ", ".join(f"{w} {unit[w]:.0f}" for w in unit) + f". Round = 2 units = {rnd:.0f} s = {rnd / 60:.1f} min. "
          f"Templates (once): 12 builds, dry seconds x {SCALE:.0f} above a 4 s start cost = {tb:.0f} s = {tb / 60:.1f} min. Typical: templates + rounds 0..12 (13) + one top-up of 2 = 15 rounds x {rnd / 60:.1f} min = {typ:.1f} h. Cap: templates + rounds 0..24 (25 rounds) x {rnd / 60:.1f} min = {cap:.1f} h (`MAXR` 24).",
          "The design target was ~9 h: the number above is what the arithmetic gives, not tuned to the target."]
else: e += ["Estimate: not computed (the dry run did not finish all 28 timed runs and 12 templates; rerun this script after it does)."]
out_dry, out_est = "\n".join(d), "\n".join(e); print(out_dry); print(); print(out_est)
if "--write" in sys.argv:
    t = open(README).read()
    if "@@DRY@@" not in t or "@@ESTIMATE@@" not in t: sys.exit("markers @@DRY@@ / @@ESTIMATE@@ not found in README")
    open(README, "w").write(t.replace("@@DRY@@", out_dry).replace("@@ESTIMATE@@", out_est))

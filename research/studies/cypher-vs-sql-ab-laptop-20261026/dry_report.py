#!/usr/bin/env python3
"""REMOVE WHEN: the cypher-vs-sql-ab-laptop study is finished. dry_report.py [--write]: after the untimed dry run (dry.sh through quiet_build; dry.log, dry/) has finished, prints the README sections "Dry run" and "ESTIMATE" computed from dry.log and
dry/ab/*.txt; with --write it replaces the markers @@DRY@@ and @@ESTIMATE@@ in README.md. Options: --readme PATH, --log PATH, --dry PATH (tests use copies).
The dry run has no gates, so the seconds between two 'done' lines of dry.log are the seconds of one run (process start, setup, all shapes, close). The estimate is a MODEL, not a measurement: per run, full seconds = (dry run seconds - the process's own t_total_s:
start-up and close) + t_graph_s x (100,000 / dry vertices) + (t_docs_s + t_reopen_s) x (1,000,000 / dry documents) + for each shape its dry seconds x (full warm-up + timed count / dry count) x (1,000,000 / dry documents for scan and groupby, which scan D).
A round = both wheels x arms A B Z + 6 x 30 s gate/cool-down; typical = 13 rounds + 2 top-up pairs (17 rounds), cap = rounds 0..30 with every gate at its 120 s cool-down cap. Traversal and write shapes are not scaled with the graph (a stated simplification)."""
import ast, os, re, statistics, sys, time
H = os.path.dirname(os.path.abspath(__file__))
def arg(n, d): return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
README, LOG, DRY = arg("--readme", f"{H}/README.md"), arg("--log", f"{H}/dry.log"), arg("--dry", f"{H}/dry")
PLAN = ast.literal_eval(re.search(r"PLAN = (\{.*?\})", open(f"{H}/cvs_ab.py").read(), re.S).group(1)); SHAPES = list(PLAN); NV_FULL, ND_FULL = 100_000, 1_000_000
log = open(LOG, errors="replace").read().splitlines(); mt = time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(LOG)))
def secs(s): h, m, x = map(int, s.split(":")); return h * 3600 + m * 60 + x
prev, per, t_first, t_last = None, {}, None, None
for l in log:
    m = re.match(r"(\d\d:\d\d:\d\d) dry run starts", l)
    if m: prev = secs(m.group(1)); t_first = m.group(1)
    m = re.match(r"(\d\d:\d\d:\d\d) (\w+) ([ABZ]) round (\d+) done", l)
    if m and prev is not None:
        t = secs(m.group(1)); per[(m.group(2), m.group(3), int(m.group(4)))] = (t - prev) % 86400; prev = t; t_last = m.group(1)
chk, val, finds, info = {}, {}, [], {}
for wl in ("jvm", "native"):
    for arm in "ABZ":
        for k in (0, 1):
            f = f"{DRY}/ab/{wl}.{arm}.{k}.txt"
            if not os.path.exists(f): continue
            t = open(f, errors="replace").read(); chk[(wl, arm, k)] = bool(re.search(r"^CHECK ok " + wl + r"\s*$", t, re.M))
            val[(wl, arm, k)] = {m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}
            m = re.search(r"^INFO .*", t, re.M); info[(wl, arm, k)] = m.group(0) if m else ""
            for m in re.finditer(r"^FINDING (\w+) (\w+) (\w+) (.*)$", t, re.M): finds.append((wl, arm, k, m.group(1), m.group(3), m.group(4)[:160]))
ok = sum(chk.values()); done = "quiet_build exit 0" in "\n".join(log)
d = ["## Dry run (untimed, no claims)", "",
     f"{mt} {t_first}-{t_last} through `quiet_build` (`NEED_GB=4 JOB_MEM_GB=6 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh`: cores 14,15, `NIGHT_DRY=1` (no gates, no cool-down), throwaway lock `~/build-scratch/cypher-vs-sql-dry.lock`, `NROUNDS=1` (rounds 0..1), "
     f"5,000 vertices / 20,000 documents / query counts x 0.1 / 200 rows per batch call, a 3 GiB heap cap on both wheels), output in `dry/`, log in `dry.log` (quiet_build exit status: {'0' if done else 'NOT 0 or not finished'}). "
     f"**{ok} of 12 timed runs have `CHECK ok`** (2 wheels x 3 arms x 2 rounds). ab.py scores 0 clean pairs on a dry run (round 0 is dropped as warm-up, one round is left): `score.py` ends WEAK, as intended.", "",
     "| wheel | arm | round 0 s | round 1 s | CHECK ok (r0, r1) | shapes ran (r1) | shape errors (r1) |", "|---|---|---|---|---|---|---|"]
for wl in ("jvm", "native"):
    for arm in "ABZ":
        i = info.get((wl, arm, 1), ""); ran = (re.search(r"ran=(\S*)", i) or [0, ""])[1]; er = (re.search(r"errors=(\[.*?\])", i) or [0, "-"])[1]
        d.append(f"| {wl} | {arm} (SQL) | {per.get((wl, arm, 0), '-')} | {per.get((wl, arm, 1), '-')} | {chk.get((wl, arm, 0), '-')}, {chk.get((wl, arm, 1), '-')} | {len(ran.split(',')) if ran else 0} of {len(SHAPES)} | {er} |".replace("A (SQL)", "A (SQL)") if arm != "B" else
                 f"| {wl} | B (Cypher) | {per.get((wl, arm, 0), '-')} | {per.get((wl, arm, 1), '-')} | {chk.get((wl, arm, 0), '-')}, {chk.get((wl, arm, 1), '-')} | {len(ran.split(',')) if ran else 0} of {len(SHAPES)} | {er} |")
d += ["", "Findings printed by the dry run (statement errors and result mismatches; the dry shapes are small, so these are about the statements, not about speed): " + (f"{len(finds)}." if finds else "none."), ""]
if finds: d += ["| wheel | arm | round | shape | kind | text |", "|---|---|---|---|---|---|"] + [f"| {w} | {a} | {k} | {s} | {kd} | {t} |" for w, a, k, s, kd, t in finds[:40]] + [""]
d += ["Seconds per run in the dry run are the gaps between the 'done' lines of `dry.log` (no gates, so back to back; the first run of a unit includes taking the lock). Per-shape seconds in the dry run (round 1, `<shape>_total_s` = warm-up + timed loop, dry counts):", "",
      "| shape | " + " | ".join(f"{w} {a}" for w in ("jvm", "native") for a in "ABZ") + " |", "|---|" + "---|" * 6]
for sh in SHAPES: d.append(f"| {sh} | " + " | ".join(f"{val[(w, a, 1)][sh + '_total_s']:.2f}" if (w, a, 1) in val and sh + "_total_s" in val[(w, a, 1)] else "-" for w in ("jvm", "native") for a in "ABZ") + " |")
full, e = {}, ["## ESTIMATE", ""]
for wl in ("jvm", "native"):
    for arm in "ABZ":
        v = val.get((wl, arm, 1)); g = per.get((wl, arm, 1))
        if not v or g is None or "t_total_s" not in v: continue
        nvd, ndd = v.get("nv", NV_FULL), v.get("nd", ND_FULL); s = max(g - v["t_total_s"], 0.0) + v["t_graph_s"] * NV_FULL / nvd + (v["t_docs_s"] + v["t_reopen_s"]) * ND_FULL / ndd
        for sh in SHAPES:
            if sh + "_total_s" not in v: continue
            cnt_full = PLAN[sh][0] + PLAN[sh][1]; s += v[sh + "_total_s"] * cnt_full / max(v[sh + "_cnt"], 1) * (ND_FULL / ndd if sh in ("scan", "groupby") else 1.0)
        full[(wl, arm)] = s
if len(full) == 6:
    proc = sum(full.values()); rnd_t = proc + 6 * 30; rnd_c = proc + 6 * 120; typ, cap = 17 * rnd_t / 3600, 31 * rnd_c / 3600
    e += [f"Estimate: {typ:.1f} h typical (cap {cap:.1f} h). It is a model, not a measurement.", "",
          "Arithmetic: per-run seconds at the full shape = (dry-run seconds - the process's t_total_s: start-up and close) + t_graph_s x 20 (5,000 -> 100,000 vertices) + (t_docs_s + t_reopen_s) x 50 (20,000 -> 1,000,000 documents) + each shape's dry seconds x (full warm-up + timed count / dry count) "
          "(scan and groupby also x 50 for the documents; traversal and write shapes are not scaled with the graph or table size). Seconds per run (jvm A B Z, native A B Z): " + ", ".join(f"{full[(w, a)]:.0f}" for w in ("jvm", "native") for a in "ABZ") + f". Sum {proc:.0f} s; plus 6 gates x 30 s = 180 s: round = {rnd_t:.0f} s = {rnd_t / 60:.1f} min. "
          f"Typical: rounds 0..12 (13) + 2 top-up pairs (4 rounds) = 17 rounds x {rnd_t / 60:.1f} min = {typ:.1f} h (22 gating figures: more top-up is possible, up to the cap). Cap: rounds 0..30 (31) with every one of the 6 gates per round at its 120 s cool-down cap: 31 x ({proc:.0f} + 720 = {rnd_c:.0f} s) = {cap:.1f} h; "
          f"with 30 s gates 31 x {rnd_t / 60:.1f} min = {31 * rnd_t / 3600:.1f} h. Sidecars: none. The design is below the ~14 h target because the task fixes the shapes, the arms and the shared round rule; longer loops or more rounds would be inflation, not a different question."]
else: e += ["Estimate: not computed (the dry run did not finish all 12 timed runs; rerun this script after it does)."]
out_dry, out_est = "\n".join(d), "\n".join(e); print(out_dry); print(); print(out_est)
if "--write" in sys.argv:
    t = open(README).read()
    if "@@DRY@@" not in t or "@@ESTIMATE@@" not in t: sys.exit("markers @@DRY@@ / @@ESTIMATE@@ not found in README")
    open(README, "w").write(t.replace("@@DRY@@", out_dry).replace("@@ESTIMATE@@", out_est))

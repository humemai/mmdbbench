#!/usr/bin/env python3
"""REMOVE WHEN: the bulk-update-delete-ab-laptop study is finished. dry_report.py [--write]: after the untimed dry run (dry.sh through quiet_build; dry.log, dry/) has finished, prints the README sections "Dry run" and "ESTIMATE" computed from dry.log and dry/ab/*.txt;
with --write it replaces the markers @@DRY@@ and @@ESTIMATE@@ in README.md. Options: --readme PATH, --log PATH, --dry PATH (tests use copies).
The dry run has no gates, so the seconds between two 'done' lines of dry.log are the seconds of one run (template copy + sync, process start, open, pattern, close, reopen and checks). The first run of the log is left out (it also contains building the dry templates).
The estimate is a MODEL, not a measurement: full seconds per run = F + SCALE x (dry seconds - F), F = fixed process start (3.5 s JVM, 1.7 s native, from the finished studies' dry tables), SCALE = full rows / dry rows (copy, pattern and checks are taken as linear in the row count, which understates
GC and page-cache effects of the 1M-row shape); per timed run + 30 s for night_arm_gate / cool-down; a round = 4 units (jvm-upd 9 arms, jvm-del 8, native-upd 9, native-del 8 = 34 runs); typical = 13 rounds + one top-up block of 2 = 15 rounds, cap = rounds 0..20 = 21 (MAXR 20)."""
import os, re, statistics, sys, time
H = os.path.dirname(os.path.abspath(__file__))
def arg(n, d): return sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
README, LOG, DRY = arg("--readme", f"{H}/README.md"), arg("--log", f"{H}/dry.log"), arg("--dry", f"{H}/dry")
ARMS = {"upd": "ABCDEZFGH", "del": "ABCEZFGH"}; UNITS = [f"{w}-{wl}" for w in ("jvm", "native") for wl in ("upd", "del")]; GATE_S = 30; FULL_ROWS = 1_000_000; TYP, CAP = 15, 21
FIX = {"jvm": 3.5, "native": 1.7}
log = open(LOG, errors="replace").read().splitlines(); mt = time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(LOG)))
def secs(s): h, m, x = map(int, s.split(":")); return h * 3600 + m * 60 + x
prev, per, t_first, t_last, first_done = None, {}, None, None, True
for l in log:
    m = re.match(r"(\d\d:\d\d:\d\d) dry run starts", l)
    if m: prev = secs(m.group(1)); t_first = m.group(1)
    m = re.match(r"(\d\d:\d\d:\d\d) ((?:jvm|native)-(?:upd|del)) ([A-Z]) round (\d+) done", l)
    if m and prev is not None:
        t = secs(m.group(1)); d = (t - prev) % 86400; prev = t; t_last = m.group(1)
        if first_done: first_done = False; continue          # includes the template builds
        per[(m.group(2), m.group(3), int(m.group(4)))] = d
chk, info = {}, {}
for u in UNITS:
    for arm in ARMS[u.split("-")[1]]:
        for k in (0, 1):
            f = f"{DRY}/ab/{u}.{arm}.{k}.txt"
            if not os.path.exists(f): continue
            t = open(f, errors="replace").read(); chk[(u, arm, k)] = bool(re.search(r"^CHECK ok " + u.split("-")[1] + r"\s*$", t, re.M))
            m = re.search(r"^INFO .*", t, re.M); info[(u, arm, k)] = m.group(0) if m else ""
ntot = sum(len(ARMS[u.split("-")[1]]) * 2 for u in UNITS); ok = sum(chk.values()); done = "quiet_build exit 0" in "\n".join(log)
rows = sorted({int(x) for i in info.values() for x in re.findall(r" n=(\d+)", i)}); heap = sorted({(re.search(r"heap_max_mib=([\d.]+)", i) or [0, "?"])[1] for (u, a_, k), i in info.items() if u.startswith("jvm")})
backs = sorted({(re.search(r"backend=(\w+)", i) or [0, "?"])[1] + ("" if True else "") for i in info.values()})
dryrows = rows[0] if len(rows) == 1 else 100000; SCALE = FULL_ROWS / dryrows
d = ["## Dry run (untimed, no claims)", "",
     f"{mt} {t_first}-{t_last} through `quiet_build` (`NEED_GB=4 JOB_MEM_GB=6 HEAVY_CPUS=14,15 bash ../../tools/quiet_build.sh ./dry.sh > dry.log 2>&1`: cores 14,15, `NIGHT_DRY=1` (no gates, no cool-down), throwaway lock `~/build-scratch/bulk-update-delete-dry.lock`, `NROUNDS=1` (rounds 0..1), "
     f"templates of {dryrows:,} documents built by `prep.sh` into `~/build-scratch/bulk-update-delete-ab/tpl-dry` (one per wheel, pins not checked in a dry run), `CHUNK` 10,000, heap cap 2048 MiB for both wheels), output in `dry/`, log in `dry.log` (quiet_build exit status: {'0' if done else 'NOT 0 or not finished'}). "
     f"**{ok} of {ntot} timed runs have `CHECK ok`** (4 units, 34 arms per round, 2 rounds); backends seen: {backs}; JVM maximum heap in the dry run {heap} MiB (a cap of the dry run; the night queue gets the bindings' default and `score.py` checks that all kept runs agree). "
     "ab.py scores 0 clean pairs on a dry run (round 0 is dropped as warm-up, one round is left): `score.py` ends WEAK, as intended. The numbers are plumbing only, never a claim.", "",
     "| unit | arm | round 0 s | round 1 s | CHECK ok (r0, r1) |", "|---|---|---|---|---|"]
for u in UNITS:
    for arm in ARMS[u.split("-")[1]]: d.append(f"| {u} | {arm} | {per.get((u, arm, 0), '-')} | {per.get((u, arm, 1), '-')} | {chk.get((u, arm, 0), '-')}, {chk.get((u, arm, 1), '-')} |")
d += ["", "Seconds per run in the dry run are the gaps between the 'done' lines of `dry.log` (no gates, so back to back; the first run of the log is left out because it includes building the dry templates). One tenth of the full shape (100,000 of 1,000,000 documents).", ""]
full = {}
for u in UNITS:
    for arm in ARMS[u.split("-")[1]]:
        v = [per[(u, arm, k)] for k in (0, 1) if (u, arm, k) in per]
        if v: f_ = FIX[u.split("-")[0]]; full[(u, arm)] = f_ + SCALE * max(statistics.median(v) - f_, 0.0)
e = ["## ESTIMATE", ""]
if len(full) == sum(len(ARMS[u.split("-")[1]]) for u in UNITS):
    unit_s = {u: sum(full[(u, a_)] for a_ in ARMS[u.split("-")[1]]) for u in UNITS}; nruns = len(full); rnd = sum(unit_s.values()) + nruns * GATE_S
    e += [f"Estimate: {TYP * rnd / 3600:.1f} h typical (cap {CAP * rnd / 3600:.1f} h). It is a model, not a measurement.", "",
          f"Arithmetic: full seconds per run = F + {SCALE:.0f} x (dry seconds - F) with F = 3.5 s (JVM) / 1.7 s (native) fixed process start; seconds per unit (all arms): " + ", ".join(f"{u} {unit_s[u]:.0f}" for u in UNITS) +
          f"; + {nruns} runs x {GATE_S} s gate/cool-down = {nruns * GATE_S} s; round = {rnd:.0f} s = {rnd / 60:.1f} min. Typical: rounds 0..12 (13) + one top-up block of 2 = {TYP} rounds x {rnd / 60:.1f} min = {TYP * rnd / 3600:.1f} h. "
          f"Cap: rounds 0..20 = {CAP} rounds = {CAP * rnd / 3600:.1f} h (`MAXR` default 20). Linear scaling understates GC and page-cache effects of the 1M-row shape; the loop arms (B, C, D, E) are the bulk of the time. No sidecars. If this is above the ~9 h target the levers are `LOOP_ROWS` (cap the loop arms, the per-row figure stays comparable) and dropping arm E from the delete unit; neither is applied here."]
else: e += [f"Estimate: not computed (the dry run did not finish all {sum(len(ARMS[u.split('-')[1]]) for u in UNITS)} arms of round 1; rerun this script after it does)."]
out_dry, out_est = "\n".join(d), "\n".join(e)
print(out_dry); print(); print(out_est)
if "--write" in sys.argv:
    t = open(README).read()
    if "@@DRY@@" not in t or "@@ESTIMATE@@" not in t: sys.exit("markers @@DRY@@ / @@ESTIMATE@@ not found in README")
    open(README, "w").write(t.replace("@@DRY@@", out_dry).replace("@@ESTIMATE@@", out_est))

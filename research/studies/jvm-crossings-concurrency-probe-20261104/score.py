#!/usr/bin/env python3
"""REMOVE WHEN: the TA-10 verdict is recorded (BACKLOG-bindings.md) and the study ../jvm-crossings-concurrency-ab-laptop-20261104 is finished or dropped.
score.py OUT: reads OUT/prof.<arm>.<unit>.<rep>.out (stdout of bench.py: RESULT / INFO / CHECK lines) and OUT/prof.<arm>.<unit>.<rep>.collapsed (async-profiler ctimer 10 ms, per thread, collapsed stacks), prints the tables and ONE line starting `VERDICT` (survive | drop | invalid), by the DROP RULE of README.md (written before any run).
UNTIMED: shares are directions, ops/s are taken under the sampler; nothing here is a speed claim. The classification is findings_table.py's of the D-1 profile (../bindings-profile-20261025), copied so that the 17.7% mixed-window reference is the same definition:
only the Python-driven worker threads count (`Thread-N`: the reader and writer threads of the window; the main thread (setup), JIT, GC and engine pool threads are left out); the category of a sample is decided by its stack and its LEAF frame (engine > java glue > libjvm leaf > LOCK leaf > Python cyclic GC > JPype C++ > JVM library > CPython).
LOCK = leaf matches futex|pthread_cond|lll_lock|syscall|sem_|pthread_mutex|__GI_|nanosleep|sched_yield. ctimer samples CPU time, so a thread blocked in futex_wait is not sampled: the share is the CPU cost of the lock and GIL hand-offs (system calls, spinning), as in D-1."""
import collections, glob, os, re, statistics, sys
OUT = sys.argv[1]; SMOKE = "smoke" in os.path.basename(OUT.rstrip("/"))
PYGC = re.compile(r"traverse|visit_|gc_collect|deduce_unreachable|subtract_refs|move_unreachable|update_refs|untrack|_PyGC|gc_")
LOCK = re.compile(r"futex|pthread_cond|lll_lock|syscall|sem_|pthread_mutex|__GI_|nanosleep|sched_yield")
GILANY = re.compile(r"take_gil|drop_gil|PyEval_RestoreThread|PyEval_SaveThread|PyThread_acquire_lock|PyCOND_|futex")   # info only: any frame of the stack
WORKER = re.compile(r"^\[Thread-\d+ tid=\d+\]$")
CATS = ["engine", "java glue", "JNI / libjvm", "lock / futex", "Python cyclic GC", "JPype C++", "JVM library", "CPython rest"]
# --- the DROP RULE (README.md, written before any run) ---
GATE_UNITS = ["cut_t2", "cut_t4"]          # the units that decide (mix `cut`, 2 and 4 Python threads); d1 and cut_t1 are reported, never decide
MARGIN_PP, MARGIN_REL = 2.0, 0.90          # at EACH gating unit: median(A) - median(B) >= 2.0 percentage points AND median(B) <= 0.90 x median(A) AND max(B reps) < min(A reps)
MIN_REPS, MIN_SAMPLES = 3, 500             # valid runs per (arm, gating unit) and worker samples per run
ARM_CFG = {"A": "main", "B": "new"}; ARM_DIR = {"A": "/x/armA/", "B": "/x/armB/"}
def classify(path):
    c = collections.Counter(); gil = 0
    for line in open(path, errors="replace"):
        s, _, n = line.rstrip("\n").rpartition(" ")
        if not n.isdigit(): continue
        n = int(n); fr = s.split(";")
        if not WORKER.match(fr[0]): continue
        fr = fr[1:]; leaf = fr[-1] if fr else ""
        if any(f.startswith("com/arcadedb/") and not f.startswith("com/arcadedb/python/") or f.startswith("io/github/jbellis/") for f in fr): k = "engine"
        elif any(f.startswith("com/arcadedb/python/") for f in fr): k = "java glue"
        elif "libjvm" in leaf: k = "JNI / libjvm"
        elif LOCK.search(leaf): k = "lock / futex"
        elif PYGC.search(leaf): k = "Python cyclic GC"
        elif "_jpype" in leaf or leaf.startswith("JP"): k = "JPype C++"
        elif any(f.startswith(("java/", "jdk/")) for f in fr): k = "JVM library"
        else: k = "CPython rest"
        c[k] += n
        if any(GILANY.search(f) for f in fr): gil += n
    return c, gil
runs = {}; problems = []
for outf in sorted(glob.glob(OUT + "/prof.*.out")):
    m = re.match(r"prof\.([AB])\.(\w+)\.(\d+)\.out$", os.path.basename(outf))
    if not m: continue
    arm, unit, rep = m[1], m[2], int(m[3]); t = open(outf, errors="replace").read(); col = outf[:-4] + ".collapsed"
    why = None
    if not re.search(r"^CHECK ok crossings\s*$", t, re.M): why = "no CHECK ok crossings"
    elif {c for c in re.findall(r"^RESULT \w+ \S+ \S+ cfg=(\S+)", t, re.M)} != {ARM_CFG[arm]}: why = f"RESULT cfg is not {ARM_CFG[arm]}"
    elif ARM_DIR[arm] not in ((re.search(r"^INFO arm tree=(\S+)", t, re.M) or [0, ""])[1] + "/"): why = f"package not imported from {ARM_DIR[arm]}"
    elif not os.path.exists(col) or os.path.getsize(col) == 0: why = "no collapsed file"
    inf = re.search(rf"^INFO unit={unit} .*warm_ops=(\d+) ops=(\d+) .* ops_s=([\d.]+)", t, re.M)
    if why is None and not inf: why = "no INFO unit line"
    if why: problems.append(f"{arm} {unit} rep {rep}: {why}"); continue
    c, gil = classify(col); tot = sum(c.values())
    if tot < MIN_SAMPLES: problems.append(f"{arm} {unit} rep {rep}: only {tot} worker samples (< {MIN_SAMPLES})"); continue
    warm, ops, ops_s = int(inf[1]), int(inf[2]), float(inf[3])
    runs.setdefault((unit, arm), []).append({"rep": rep, "tot": tot, "share": {k: 100.0 * c[k] / tot for k in CATS}, "gil": 100.0 * gil / tot, "ops_s": ops_s, "lock_us_op": c["lock / futex"] * 10_000.0 / max(warm + ops, 1)})
med = lambda xs: statistics.median(xs) if xs else float("nan")
rng = lambda xs: f"{min(xs):.1f}-{max(xs):.1f}" if xs else "-"
units = sorted({u for u, _ in runs}, key=lambda u: (u.split("_")[0], int(u.rsplit("_t", 1)[1])))
print(f"PROBE {OUT}: valid runs {sum(len(v) for v in runs.values())}; problems {len(problems)}")
for p in problems: print("  PROBLEM " + p)
print("\n### ops/s and lock share per unit (median over reps; range in brackets; ops/s under the sampler; lock share = share of the worker threads' CPU samples)\n")
print("| unit | threads | arm | reps | ops/s | lock / futex % | lock CPU us/op | GIL-any % (info) | engine % | java glue % | JNI/libjvm % | JPype C++ % | CPython rest % |\n|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for u in units:
    for arm in "AB":
        rs = runs.get((u, arm), [])
        if not rs: print(f"| {u} | {u.rsplit('_t', 1)[1]} | {arm} | 0 | - | - | - | - | - | - | - | - | - |"); continue
        sh = lambda k: [r["share"][k] for r in rs]
        print(f"| {u} | {u.rsplit('_t', 1)[1]} | {arm} | {len(rs)} | {med([r['ops_s'] for r in rs]):.0f} [{rng([r['ops_s'] for r in rs])}] | {med(sh('lock / futex')):.1f} [{rng(sh('lock / futex'))}] | {med([r['lock_us_op'] for r in rs]):.2f} | {med([r['gil'] for r in rs]):.1f} | {med(sh('engine')):.1f} | {med(sh('java glue')):.1f} | {med(sh('JNI / libjvm')):.1f} | {med(sh('JPype C++')):.1f} | {med(sh('CPython rest')):.1f} |")
def cell(u):
    a = [r["share"]["lock / futex"] for r in runs.get((u, "A"), [])]; b = [r["share"]["lock / futex"] for r in runs.get((u, "B"), [])]
    return a, b
print("\n### drop rule per unit (lock / futex share, B against A; gating units are marked)\n")
print("| unit | gating | A median | B median | A - B (pp) | B / A | max(B) < min(A) | margin met |\n|---|---|---|---|---|---|---|---|")
met = {}
for u in units:
    a, b = cell(u)
    if not a or not b: print(f"| {u} | {'yes' if u in GATE_UNITS else 'no'} | - | - | - | - | - | - |"); continue
    am, bm = med(a), med(b); sep = max(b) < min(a); ok = (am - bm >= MARGIN_PP) and (bm <= MARGIN_REL * am) and sep; met[u] = ok
    print(f"| {u} | {'yes' if u in GATE_UNITS else 'no'} | {am:.1f} | {bm:.1f} | {am - bm:.1f} | {bm / am if am else float('nan'):.2f} | {'yes' if sep else 'no'} | {'yes' if ok else 'no'} |")
valid = all(len(runs.get((u, arm), [])) >= MIN_REPS for u in GATE_UNITS for arm in "AB")
print(f"\nrule: at EACH gating unit {GATE_UNITS}: A - B >= {MARGIN_PP} pp AND B <= {MARGIN_REL} x A AND max(B reps) < min(A reps); valid = >= {MIN_REPS} valid runs per arm and gating unit.")
fig = "; ".join(f"{u}: A {med(cell(u)[0]):.1f}% B {med(cell(u)[1]):.1f}%" for u in GATE_UNITS if cell(u)[0] and cell(u)[1])
if SMOKE: print("VERDICT smoke (plumbing only, not a verdict): " + (fig or "no gating figures"))
elif not valid: print("VERDICT invalid: a gating unit lacks %d valid runs on an arm (%s); rerun the probe, decide nothing" % (MIN_REPS, "; ".join(problems[:3]) or "see the table"))
elif all(met.get(u) for u in GATE_UNITS): print(f"VERDICT survive: B lowers the lock / futex share by the margin at {', '.join(GATE_UNITS)} ({fig})")
else: print(f"VERDICT drop: B does not lower the lock / futex share by the margin at every gating unit ({fig}); drop TA-10 with these figures")

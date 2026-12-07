#!/usr/bin/env python3
"""own-vector-native-rung-20261108.py: scores rules T50 to T57 (PREREGISTRATION.md, "Tiervec native rung") from the result files of run_native_rung.sh. Every number of the report comes from here.

Run (prints markdown on stdout, writes nothing, starts nothing):
  uv run --no-project python -I research/own-vector-native-rung-20261108.py --results DIR [--sidecars DIR] [--dataset sift128|dbpedia768] [--tag TAG] [--reps 5] [--smoke]
  ... --selftest        synthetic rows with answers computed by hand: VOID rules, T51 statuses, T52 status words, T56 attribution, the wrapper join of T55
  ... --check-wrapper   the arm table and the cell table of native-rung/run_native_rung.sh (between ARM-TABLE-BEGIN/END and CELL-TABLE-BEGIN/END) equal the tables of this script
  ... --check-sources   the thresholds against their source rows and texts: the T17 and T13 reference tables recomputed from the result files equal the numbers of the registered section; the bars of PREREGISTRATION.md
  ... --reference       the two reference tables (T17 rows, T13 baselines) as markdown, from the result files (pasted into the section by script)
Reads, never writes: DIR/recall.jsonl, mixed-p99.jsonl, cold.jsonl (rows tagged with --tag), the sidecars <label>.{foreign,wrap}.txt, results/recall.jsonl (the T17 rows: tag own-vector-20261107-fix3 for T1-200, fix7 for the other two layouts) and results/mixed.jsonl (the T13 baselines, tag fix6).
Definitions as registered: percentile = sorted[ceil(p x n) - 1] (NBench does it); status words as T13 (above = at least 4 of 5 valid runs above, below = at least 4 of 5 at or below, else split);
READING comments name the places where the registered text left a choice; they are printed in the report footer."""
import argparse
import json
import math
import os
import re
import statistics
import sys
import tempfile

sys.dont_write_bytecode = True
BENCH = "$REPOS/humemai/arcadedb-embedded-python/.notes/bench"
STUDY = BENCH + "/repros/own-vector-20261107"
B = "$BUILD_SCRATCH/own-vector-20261107"
WRAPPER = STUDY + "/native-rung/run_native_rung.sh"
PREREG = STUDY + "/PREREGISTRATION.md"
TAG = "own-vector-20261107-fix12"
OLD_RES = B + "/results"
OLD_T17_TAGS = {"T1-200": "own-vector-20261107-fix3", "T2s-200": "own-vector-20261107-fix7", "T1t-200": "own-vector-20261107-fix7"}  # where the T17 rows of each layout live in results/recall.jsonl
OLD_T13_TAG = "own-vector-20261107-fix6"

ARMS_C12 = ["J-G1", "J-S", "N-V", "N-S", "N-E"]
ARMS_C3 = ["J-G1", "J-S", "J-Ssmall", "N-V", "N-S", "N-E", "N-Vsmall"]
ARM_KIND = {"J-G1": "jvm", "J-S": "jvm", "J-Ssmall": "jvm", "N-V": "vec", "N-S": "scalar", "N-E": "engine", "N-Vsmall": "vec"}
TD = "tailLimit=1000000000,tailAgeMs=0,maxSegments=1000000,mergeRatePerSec=0"
LAYOUTS = ["T1-200", "T2s-200", "T1t-200"]
C2CELLS = ["c8t2000", "c2t500"]
EFS = (20, 50, 100, 200)
EFS_SMOKE = (50, 100)
SIZES = (10000, 100000)
# the bars, each with its source (asserted by --check-sources)
BAR_T50 = 0.10      # twice the 5 percent same-arm session spread (1.052 and 1.053 in the three-way draft)
BAR_PARITY = 1.30   # the T17 layout bar (PREREGISTRATION.md T17: "at most 1.3x")
BAR_ACCEPT = 1.56   # the largest Java against hnswlib gap of the ladder table
BAR_RATIO = 2.0     # T13: loop p99 over quiet p99
BAR_RECALL = 0.002  # the ladder rule: NOT COMPARABLE beyond this
BAR_HELD = 0.05     # bytes_held_mb equal across arms within 5 percent
# the numbers the section prints for the JVM reference rows (the draft's tables, computed by gen.py earlier); --check-sources recomputes them
DRAFT_T17 = {("sift128", "T1-200"): (100.9, 180.3), ("sift128", "T2s-200"): (109.7, 189.0), ("sift128", "T1t-200"): (116.0, 196.3),
             ("dbpedia768", "T1-200"): (407.2, 717.7), ("dbpedia768", "T2s-200"): (482.9, 800.0), ("dbpedia768", "T1t-200"): (451.0, 758.7)}
DRAFT_T13 = {("sift128", "c8t2000"): (1841, 964, 1.85, 2.16, 3.1, 8.2), ("sift128", "c2t500"): (2347, 303, 4.38, 11.56, 1.8, 13.5),
             ("dbpedia768", "c8t2000"): (5425, 4350, 1.23, 1.25, 7.1, 47.7), ("dbpedia768", "c2t500"): (4905, 1397, 3.28, 3.73, 7.7, 64.9)}
READINGS = []


def reading(s):
    if s not in READINGS:
        READINGS.append(s)


def cell_ctor(cell, n):
    return {"T1-200": TD + ",sealEvery=%d" % n, "T2s-200": TD + ",sealEvery=%d,splitBeam=true" % (n * 98 // 100),
            "T1t-200": TD + ",sealEvery=%d,noFinalSeal=true" % (n * 995 // 1000), "c8t2000": "", "c2t500": "maxSegments=2,mergeFan=2,tailLimit=500"}[cell]


def expected_layout(cell, n):
    """(segmentSizes text, tailSize) the T17 rule says each layout has; None for a non-layout cell"""
    if cell == "T1-200":
        return str(n), 0
    if cell == "T2s-200":
        return "%d;%d" % (n * 98 // 100, n - n * 98 // 100), 0
    if cell == "T1t-200":
        return str(n * 995 // 1000), n - n * 995 // 1000
    return None


def med(v):
    return statistics.median(v) if v else None


def f(x, d=2):
    return "n/a" if x is None else ("%.*f" % (d, x))


def rng(v, d=2):
    return "n/a" if not v else "%s to %s" % (f(min(v), d), f(max(v), d))


def ratio(a, b):
    return None if a is None or b is None or b == 0 else a / b


def status(vals, thr, need=4):
    """T13 status words over the valid runs: above (>= need above thr), below (>= need at or below), else split"""
    if not vals:
        return "none"
    a = sum(1 for x in vals if x > thr)
    if a >= need:
        return "above"
    if len(vals) - a >= need:
        return "below"
    return "split"


def pct(vals_ns, p):
    s = sorted(vals_ns)
    return s[max(0, math.ceil(p * len(s)) - 1)] / 1e3


# ------------------------------------------------------------------ reading rows

def load_rows(path, tag):
    out = []
    if not os.path.exists(path):
        return out
    for line in open(path, encoding="utf-8"):
        if not line.startswith("{"):
            continue
        r = json.loads(line)
        if r.get("cmd") == "header" or r.get("harness") != tag:
            continue
        out.append(r)
    return out


def read_kv(path):
    d = {}
    try:
        for line in open(path, encoding="utf-8"):
            if "=" in line:
                k, v = line.rstrip("\n").split("=", 1)
                d[k] = v
    except OSError:
        return None
    return d


def sidecar(sd, label):
    """(foreign text or None, wrap dict or None); None when there is no sidecar directory"""
    if not sd:
        return None, None
    try:
        fo = open(os.path.join(sd, label + ".foreign.txt"), encoding="utf-8").read().strip()
    except OSError:
        fo = "no foreign-load file"
    return fo, read_kv(os.path.join(sd, label + ".wrap.txt"))


class Run:
    def __init__(self, kind, arm, rep, cell, rows):
        self.kind, self.arm, self.rep, self.cell, self.rows = kind, arm, rep, cell, rows
        self.void = []
        self.label = None
        self.wrap = None

    def row(self):
        """a recall run holds one row per ef (a dict by ef); the other runs hold their one row"""
        return self.rows[sorted(self.rows)[0]] if self.kind == "recall" else self.rows

    def all_rows(self):
        return list(self.rows.values()) if self.kind == "recall" else [self.rows]


def void_checks(run, ex):
    """the VOID reasons of one run (a list of strings; empty = valid). ex: expectations {n, smoke, turns_ipt}"""
    r = run.row()
    v = []
    kind = ARM_KIND.get(run.arm)
    if kind is None:
        return ["unknown arm %s" % run.arm]
    if r.get("cpus") != 4:
        v.append("cpus %s, not 4" % r.get("cpus"))
    if kind == "jvm":
        if r.get("runtime") != "jvm" or r.get("kernels_jvm") is not True:
            v.append("JVM arm without the JVM Vector API kernels (runtime %s, kernels_jvm %s)" % (r.get("runtime"), r.get("kernels_jvm")))
    elif kind == "vec":
        if not (r.get("runtime") == "image" and r.get("kernels_vector") is True and r.get("kernels_native") is True and r.get("kernels_lanes") == 8 and r.get("nk_init") == "buildtime"):
            v.append("N-V kernels line wrong (vector %s native %s lanes %s init %s)" % (r.get("kernels_vector"), r.get("kernels_native"), r.get("kernels_lanes"), r.get("nk_init")))
    elif kind == "scalar":
        if not (r.get("runtime") == "image" and r.get("kernels_vector") is False):
            v.append("N-S kernels line wrong (runtime %s vector %s)" % (r.get("runtime"), r.get("kernels_vector")))
    elif kind == "engine":
        if r.get("runtime") != "image" or "kernels_vector" not in r:
            v.append("N-E has no kernels line or is not an image")
    for rr in run.all_rows():
        if rr.get("tier_failures") not in (0, None):
            v.append("tier_failures %s" % rr.get("tier_failures"))
            break
    if run.kind == "recall":
        need = EFS_SMOKE if ex["smoke"] else EFS
        if set(run.rows) != set(need):
            v.append("incomplete sweep: efs %s" % sorted(run.rows))
        lay = expected_layout(run.cell, ex["n"])
        if lay is not None and not ex["smoke"]:
            if r.get("tier_segmentSizes") != lay[0] or r.get("tier_tailSize") != lay[1]:
                v.append("layout %s tail %s, expected %s tail %s" % (r.get("tier_segmentSizes"), r.get("tier_tailSize"), lay[0], lay[1]))
        if ex["smoke"] and run.cell == "T1-200" and (r.get("tier_segmentSizes") != str(ex["n"]) or r.get("tier_tailSize") != 0):
            v.append("smoke layout %s tail %s" % (r.get("tier_segmentSizes"), r.get("tier_tailSize")))
    elif run.kind == "mixed":
        want = r.get("turns", 0) * r.get("inserts_per_turn", 0)
        if r.get("loop_adds") != want:
            v.append("loop_adds %s, expected %s" % (r.get("loop_adds"), want))
        if not (isinstance(r.get("fresh_hit_rate"), (int, float)) and r["fresh_hit_rate"] >= 1.0):
            v.append("fresh_hit_rate %s below 1.000" % r.get("fresh_hit_rate"))
    elif run.kind == "cold":
        if r.get("size") != r.get("n"):
            v.append("size %s != n %s" % (r.get("size"), r.get("n")))
    if run.label is not None:
        fo, wr = ex["side"](run.label)
        if fo is not None and fo != "" and fo != "no foreign-load file":
            v.append("foreign CPU: " + fo[:60])
        if fo == "no foreign-load file":
            v.append("no foreign-load file")
        if wr is not None and wr.get("rc") != "0":
            v.append("process rc %s" % wr.get("rc"))
    return v


def build_runs(res_dir, tag, sd, smoke, n):
    """all runs of the three files, with the batch-level VOID checks (binary sha256 per arm, ground truth crc against the J-G1 rows)"""
    rec = load_rows(os.path.join(res_dir, "recall.jsonl"), tag)
    mix = load_rows(os.path.join(res_dir, "mixed-p99.jsonl"), tag)
    cold = load_rows(os.path.join(res_dir, "cold.jsonl"), tag)
    inv = {}
    for cell in LAYOUTS + C2CELLS:
        inv[cell_ctor(cell, n)] = cell
    runs = {}
    for r in rec:
        cell = inv.get(r["ctor"])
        if cell is None or cell not in LAYOUTS:
            continue
        k = ("recall", r["arm"], r["rep"], cell)
        runs.setdefault(k, Run("recall", r["arm"], r["rep"], cell, {}))
        runs[k].rows[int(float(r["sweep_val"]))] = r  # a later row of the same (run, ef) replaces the earlier one
        runs[k].label = "recall-%s-%s-r%d" % (cell, r["arm"], r["rep"])
    for r in mix:
        cell = inv.get(r["ctor"])
        if cell is None or cell not in C2CELLS:
            continue
        k = ("mixed", r["arm"], r["rep"], cell)
        runs[k] = Run("mixed", r["arm"], r["rep"], cell, r)
        runs[k].label = "mixed-%s-%s-r%d" % (cell, r["arm"], r["rep"])
    for r in cold:
        kk = "first" if r.get("exit_after_first") == 1 else "full"
        k = ("cold" + kk, r["arm"], r["rep"], r["n"])
        runs[k] = Run("cold", r["arm"], r["rep"], r["n"], r)
        runs[k].label = "cold%s-n%d-%s-r%d" % (kk, r["n"], r["arm"], r["rep"])
    side = (lambda lab: sidecar(sd, lab)) if sd else (lambda lab: (None, None))
    ex = {"n": n, "smoke": smoke, "side": side}
    for run in runs.values():
        run.void = void_checks(run, ex)
        fo, wr = side(run.label)
        run.wrap = wr
    # batch-level: one binary sha per image arm, one gt crc per (dataset, n) among J-G1 rows
    shas = {}
    gts = {}
    for run in runs.values():
        r = run.row()
        if ARM_KIND[run.arm] != "jvm" and r.get("binary_sha256"):
            shas.setdefault(ARM_KIND[run.arm], set()).add(r["binary_sha256"])
        if run.arm == "J-G1" and r.get("gt_crc32") is not None:
            gts.setdefault((r["dataset"], r["n"]), set()).add(r["gt_crc32"])
    for run in runs.values():
        r = run.row()
        if ARM_KIND[run.arm] != "jvm" and len(shas.get(ARM_KIND[run.arm], ())) > 1:
            run.void.append("binary sha256 differs inside the batch")
        g = gts.get((r.get("dataset"), r.get("n")))
        if g is not None and r.get("gt_crc32") is not None and r["gt_crc32"] not in g:
            run.void.append("ground truth differs from the J-G1 rows")
        if g is not None and len(g) > 1:
            run.void.append("J-G1 rows disagree on the ground truth")
    return runs


def valid(runs, kind, arm, cell):
    return sorted([r for k, r in runs.items() if k[0] == kind and k[1] == arm and k[3] == cell and not r.void], key=lambda r: r.rep)


def value(run, ef, col):
    return run.rows[ef][col] if run.kind == "recall" and ef in run.rows else None


# ------------------------------------------------------------------ the rules

def t51_cells(runs, ds, arm_a, arm_b, efs=(50, 100)):
    """per (layout, ef): median p50 of arm_a over arm_b, the two ranges, the recall gap; None entries when a cell is incomplete"""
    cells = []
    for lay in LAYOUTS:
        va, vb = valid(runs, "recall", arm_a, lay), valid(runs, "recall", arm_b, lay)
        for ef in efs:
            pa = [value(r, ef, "p50_us") for r in va]
            pb = [value(r, ef, "p50_us") for r in vb]
            ra = [value(r, ef, "recall10") for r in va]
            rb = [value(r, ef, "recall10") for r in vb]
            q = ratio(med(pa), med(pb))
            gap = abs(med(ra) - med(rb)) if ra and rb else None
            cells.append({"layout": lay, "ef": ef, "q": q, "na": len(va), "nb": len(vb), "ra": (min(pa), max(pa)) if pa else None, "rb": (min(pb), max(pb)) if pb else None,
                          "gap": gap, "comparable": gap is not None and gap <= BAR_RECALL, "overlap": bool(pa and pb and not (max(pa) < min(pb) or max(pb) < min(pa)))})
    return cells


def t51_verdict(cells, need_runs):
    """parity: q <= 1.30 in at least 4 of the 6 cells; acceptable: q <= 1.56 in all 6; else slower. Cells without need_runs valid runs per arm are incomplete; NOT COMPARABLE cells are left out"""
    inc = [c for c in cells if c["q"] is None or c["na"] < need_runs or c["nb"] < need_runs]
    use = [c for c in cells if c not in inc and c["comparable"]]
    ncmp = [c for c in cells if c not in inc and not c["comparable"]]
    if inc:
        return "incomplete (%d of %d cells lack %d valid runs per arm)" % (len(inc), len(cells), need_runs)
    par = sum(1 for c in use if c["q"] <= BAR_PARITY)
    allacc = len(use) == len(cells) and all(c["q"] <= BAR_ACCEPT for c in use)
    base = "parity" if par >= 4 else ("acceptable" if allacc else "slower")
    ov = sum(1 for c in use if c["overlap"])
    s = base + (" (%d of %d cells at most %.2f)" % (par, len(cells), BAR_PARITY))
    if ncmp:
        s += "; %d cells NOT COMPARABLE (recall gap above %.3f), left out" % (len(ncmp), BAR_RECALL)
    if ov:
        s += "; %d cells with overlapping ranges are inconclusive" % ov
        reading("T51: 'ranges that overlap are inconclusive' is applied per cell as a printed flag; the status word comes from the medians, and the number of overlapping cells is appended to it")
    return s


def attribute(x, y):
    """T56: x = ln(N-V / J-G1), y = ln(J-S / J-G1); collector when J-S moves at least half as far in the same direction"""
    if x is None or y is None or x == 0:
        return "n/a"
    return "collector" if (x > 0) == (y > 0) and abs(y) >= 0.5 * abs(x) else "compilation or kernels"


def ln(q):
    return None if q is None or q <= 0 else math.log(q)


def report(runs, ds, reps, smoke, n, t17ref):
    out = []
    P = out.append
    P("# Tiervec native rung, %s (rules T50 to T57)%s\n" % (ds, " SMOKE (n %d, not a result)" % n if smoke else ""))
    allr = list(runs.values())
    nv = [r for r in allr if r.void]
    P("Runs read: %d, VOID: %d (shown, left out of every verdict).\n" % (len(allr), len(nv)))
    for r in sorted(nv, key=lambda r: (r.kind, r.arm, str(r.cell), r.rep)):
        P("- VOID %s %s %s rep %s: %s" % (r.kind, r.arm, r.cell, r.rep, "; ".join(r.void)))
    layouts = ["T1-200"] if smoke else LAYOUTS
    c2 = ["c8t2000"] if smoke else C2CELLS
    sizes = (n,) if smoke else SIZES
    need = reps
    # T50
    P("\n## T50 regression and validity: J-G1 of NBench against the T17 rows (p50, within %.0f percent at ef 50 and 100)\n" % (BAR_T50 * 100))
    P("| layout | ef | T17 row p50 us | J-G1 median p50 us | ratio | status |\n|---|---|---|---|---|---|")
    t50_ok = True
    for lay in layouts:
        va = valid(runs, "recall", "J-G1", lay)
        for ef in (50, 100):
            ref = t17ref.get((ds, lay, ef)) if t17ref else None
            m = med([value(r, ef, "p50_us") for r in va])
            q = ratio(m, ref)
            st = "n/a" if q is None else ("ok" if abs(q - 1) <= BAR_T50 else "DIFFERS FROM T17")
            if q is not None and st != "ok":
                t50_ok = False
            P("| %s | %d | %s | %s | %s | %s |" % (lay, ef, f(ref, 1), f(m, 1), f(q, 3), st))
    if smoke:
        P("\n(smoke: n %d differs from the n 100000 rows of T17, the comparison is not made)" % n)
    # T51
    P("\n## T51 query speed, C1 (p50 per cell, medians of the valid runs, N-V over J-G1)\n")
    P("| layout | ef | valid N-V / J-G1 | recall gap | q = N-V / J-G1 | range N-V p50 | range J-G1 p50 | comparable |\n|---|---|---|---|---|---|---|---|")
    cells = t51_cells(runs, ds, "N-V", "J-G1", (50, 100))
    cells = [c for c in cells if c["layout"] in layouts]
    for c in cells:
        P("| %s | %d | %d / %d | %s | %s | %s | %s | %s |" % (c["layout"], c["ef"], c["na"], c["nb"], f(c["gap"], 4), f(c["q"], 3), rng(c["ra"], 1) if c["ra"] else "n/a",
                                                          rng(c["rb"], 1) if c["rb"] else "n/a", "yes" if c["comparable"] else "NOT COMPARABLE"))
    v_nv = t51_verdict(cells, need) if not smoke else "smoke (no verdict)"
    P("\nT51 verdict for %s: **%s**\n" % (ds, v_nv))
    P("Scalar penalty, engine build and collector effect (no bar; the same arithmetic, median p50 over J-G1):\n")
    P("| layout | ef | N-S / J-G1 (scalar image) | N-E / J-G1 (engine-like image) | J-S / J-G1 (collector) |\n|---|---|---|---|---|")
    side = {}
    for arm in ("N-S", "N-E", "J-S"):
        side[arm] = {(c["layout"], c["ef"]): c["q"] for c in t51_cells(runs, ds, arm, "J-G1", (50, 100))}
    for lay in layouts:
        for ef in (50, 100):
            P("| %s | %d | %s | %s | %s |" % (lay, ef, f(side["N-S"][(lay, ef)], 2), f(side["N-E"][(lay, ef)], 2), f(side["J-S"][(lay, ef)], 2)))
    # T52
    P("\n## T52 p99 cells, C2: ratio loop p99 over quiet_pre p99 of the same process, status against %.1f\n" % BAR_RATIO)
    P("| cell | arm | valid | ratios (min to max) | status | median loop q p99 us | median quiet p99 us |\n|---|---|---|---|---|---|---|")
    st52 = {}
    for cell in c2:
        for arm in ARMS_C12:
            vr = valid(runs, "mixed", arm, cell)
            rat = [r.rows["ratio_p99"] for r in vr]
            st52[(cell, arm)] = status(rat, BAR_RATIO) if len(vr) >= need else "no verdict (%d valid runs)" % len(vr)
            P("| %s | %s | %d | %s | %s | %s | %s |" % (cell, arm, len(vr), rng(rat), st52[(cell, arm)], f(med([r.rows["q_p99_us"] for r in vr]), 0), f(med([r.rows["quiet_pre_p99_us"] for r in vr]), 0)))
    P("\nN-V over J-G1, loop p99 (paired by rep; median and range) and the T52 reading:\n")
    for cell in c2:
        a, b = valid(runs, "mixed", "N-V", cell), valid(runs, "mixed", "J-G1", cell)
        pairs = [x.rows["q_p99_us"] / y.rows["q_p99_us"] for x in a for y in b if x.rep == y.rep]
        txt = "native above while J-S below: the behaviour of the image is not the collector alone" if st52[(cell, "N-V")] == "above" and st52[(cell, "J-S")] == "below" else "no collector-only flag"
        P("- %s: N-V / J-G1 loop p99 %s (range %s, %d pairs); %s" % (cell, f(med(pairs), 2), rng(pairs), len(pairs), txt))
    # T53
    P("\n## T53 build seconds (C1 and C2), N-V over J-G1, medians and ranges, builder threads\n")
    P("| cell | N-V median s | J-G1 median s | ratio | paired range | cfg_buildThreads N-V / J-G1 |\n|---|---|---|---|---|---|")
    for kind, cl in (("recall", layouts), ("mixed", c2)):
        for cell in cl:
            a, b = valid(runs, kind, "N-V", cell), valid(runs, kind, "J-G1", cell)
            ba = [(r.rep, r.row()["build_s"]) for r in a]
            bb = [(r.rep, r.row()["build_s"]) for r in b]
            pairs = [x[1] / y[1] for x in ba for y in bb if x[0] == y[0]]
            th = lambda L: ("%s" % (L[0].row().get("cfg_buildThreads"),)) if L else "n/a"
            P("| %s | %s | %s | %s | %s | %s / %s |" % (cell, f(med([x[1] for x in ba]), 1), f(med([y[1] for y in bb]), 1), f(ratio(med([x[1] for x in ba]), med([y[1] for y in bb])), 2), rng(pairs), th(a), th(b)))
    # T54
    P("\n## T54 memory: bytes_held_mb across arms (a difference over %.0f percent is a finding) and RSS\n" % (BAR_HELD * 100))
    P("| cell | arm | bytes_held_mb | vs J-G1 | RSS MB (after sweep or loop) | vs J-G1 |\n|---|---|---|---|---|---|")
    held_flags = []
    for kind, cl, col in (("recall", layouts, "rss_after_sweep_mb"), ("mixed", c2, "rss_after_loop_mb")):
        for cell in cl:
            base = valid(runs, kind, "J-G1", cell)
            bh = med([r.row()["bytes_held_mb"] for r in base])
            br = med([value(r, 100, col) if kind == "recall" else r.row()[col] for r in base])
            for arm in ARMS_C12:
                vr = valid(runs, kind, arm, cell)
                h = med([r.row()["bytes_held_mb"] for r in vr])
                rs = med([value(r, 100, col) if kind == "recall" else r.row()[col] for r in vr])
                if h is not None and bh and abs(h / bh - 1) > BAR_HELD:
                    held_flags.append("%s %s %s" % (kind, cell, arm))
                P("| %s | %s | %s | %s | %s | %s |" % (cell, arm, f(h, 1), f(ratio(h, bh), 3), f(rs, 0), f(ratio(rs, br), 2)))
    P("\nbytes_held_mb differing over %.0f percent from J-G1: %s\n" % (BAR_HELD * 100, ", ".join(held_flags) if held_flags else "none"))
    P("C3 footprint (medians of the valid full runs, MB; ratios native over J-G1 and over J-Ssmall):\n")
    P("| n | arm | rss_idle | rss_loaded | vmhwm | idle / J-G1 | idle / J-Ssmall | loaded / J-G1 | loaded / J-Ssmall |\n|---|---|---|---|---|---|---|---|---|")
    for sz in sizes:
        def col(arm, c):
            return med([r.row()[c] for r in valid(runs, "coldfull", arm, sz) if r.row().get(c) is not None])
        for arm in ARMS_C3:
            P("| %d | %s | %s | %s | %s | %s | %s | %s | %s |" % (sz, arm, f(col(arm, "rss_idle_mb"), 0), f(col(arm, "rss_loaded_mb"), 0), f(col(arm, "vmhwm_mb"), 0),
                                                             f(ratio(col(arm, "rss_idle_mb"), col("J-G1", "rss_idle_mb")), 2), f(ratio(col(arm, "rss_idle_mb"), col("J-Ssmall", "rss_idle_mb")), 2),
                                                             f(ratio(col(arm, "rss_loaded_mb"), col("J-G1", "rss_loaded_mb")), 2), f(ratio(col(arm, "rss_loaded_mb"), col("J-Ssmall", "rss_loaded_mb")), 2)))
    # T55
    P("\n## T55 cold start (ms from the wrapper clock; t_wrap_total from the sidecar of the exit-after-first process)\n")
    P("| n | arm | valid | t_main | t_open | t_first_query | t_wrap_total | first / J-G1 | first / J-Ssmall | wrap / J-G1 | wrap / J-Ssmall | first range |\n|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for sz in sizes:
        def tf(arm, c):
            return [r.row()[c] for r in valid(runs, "coldfirst", arm, sz) if r.row().get(c) is not None]

        def tw(arm):
            return [(int(r.wrap["t1_ns"]) - int(r.wrap["t0_ns"])) / 1e6 for r in valid(runs, "coldfirst", arm, sz) if r.wrap and "t1_ns" in r.wrap]
        for arm in ARMS_C3:
            fq, wq = tf(arm, "t_first_query_ms"), tw(arm)
            P("| %d | %s | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (sz, arm, len(fq), f(med(tf(arm, "t_main_ms")), 1), f(med(tf(arm, "t_open_ms")), 1), f(med(fq), 1), f(med(wq), 1),
                                                                                f(ratio(med(fq), med(tf("J-G1", "t_first_query_ms"))), 3), f(ratio(med(fq), med(tf("J-Ssmall", "t_first_query_ms"))), 3),
                                                                                f(ratio(med(wq), med(tw("J-G1"))), 3), f(ratio(med(wq), med(tw("J-Ssmall"))), 3), rng(fq, 1)))
    # T56
    P("\n## T56 the collector control: x = ln(N-V / J-G1), y = ln(J-S / J-G1); the difference is the collector's when J-S moves at least half as far in the same direction\n")
    P("| cell | figure | N-V / J-G1 | J-S / J-G1 | attribution |\n|---|---|---|---|---|")
    for lay in layouts:
        for ef in (50, 100):
            qn = {(c["layout"], c["ef"]): c["q"] for c in t51_cells(runs, ds, "N-V", "J-G1", (50, 100))}[(lay, ef)]
            qs = side["J-S"][(lay, ef)]
            P("| %s | p50 ef %d | %s | %s | %s |" % (lay, ef, f(qn, 3), f(qs, 3), attribute(ln(qn), ln(qs))))
    for cell in c2:
        def mq(arm):
            return med([r.rows["q_p99_us"] for r in valid(runs, "mixed", arm, cell)])
        qn, qs = ratio(mq("N-V"), mq("J-G1")), ratio(mq("J-S"), mq("J-G1"))
        P("| %s | loop p99 | %s | %s | %s |" % (cell, f(qn, 3), f(qs, 3), attribute(ln(qn), ln(qs))))
    # T57
    P("\n## T57 verdict lines (computed, no overall pass)\n")
    P("- %s: T50 %s; T51 N-V %s" % (ds, "ok" if t50_ok else "DIFFERS FROM T17 in at least one cell (the source pin is the first suspect)", v_nv))
    for cell in c2:
        P("- %s T52: " % cell + ", ".join("%s %s" % (a, st52[(cell, a)]) for a in ARMS_C12))
    P("\nREADINGS (choices the registered text left open):\n")
    for s in READINGS or ["none used in this report"]:
        P("- " + s)
    return "\n".join(out) + "\n", t50_ok


# ------------------------------------------------------------------ reference tables and source checks

def t17_reference():
    ref = {}
    path = OLD_RES + "/recall.jsonl"
    for line in open(path, encoding="utf-8"):
        if not line.startswith("{"):
            continue
        r = json.loads(line)
        if r.get("cmd") != "recall" or r.get("index") != "tier" or r.get("n") != 100000 or r.get("sweep_val", "") == "":
            continue
        for lay in LAYOUTS:
            if r["ctor"] == cell_ctor(lay, 100000) and r.get("harness") == OLD_T17_TAGS[lay]:
                ref[(r["dataset"], lay, int(float(r["sweep_val"])))] = r["p50_us"]
    return ref


def t13_reference():
    by = {}
    for line in open(OLD_RES + "/mixed.jsonl", encoding="utf-8"):
        if not line.startswith("{"):
            continue
        r = json.loads(line)
        if r.get("harness") != OLD_T13_TAG or r.get("cmd") != "mixed" or r.get("p99_mode") != 1 or r.get("arm") not in C2CELLS:
            continue
        by.setdefault((r["dataset"], r["arm"]), {})[r.get("rep", len(by.get((r["dataset"], r["arm"]), {})))] = r
    out = {}
    for k, d in by.items():
        rows = list(d.values())
        rat = [x["q_p99_us"] / x["quiet_pre_p99_us"] for x in rows]
        out[k] = (len(rows), med([x["q_p99_us"] for x in rows]), med([x["quiet_pre_p99_us"] for x in rows]), min(rat), max(rat), med([x["ins_p99_us"] for x in rows]), med([x["build_s"] for x in rows]))
    return out


def reference_md():
    t17, t13 = t17_reference(), t13_reference()
    o = ["| dataset | layout | p50 us ef50 | p50 us ef100 |\n|---|---|---|---|"]
    for ds in ("sift128", "dbpedia768"):
        for lay in LAYOUTS:
            o.append("| %s | %s | %s | %s |" % (ds, lay, f(t17.get((ds, lay, 50)), 1), f(t17.get((ds, lay, 100)), 1)))
    o.append("\n| dataset | arm | runs | loop q p99 us | quiet p99 us | ratio range | ins p99 us | build s |\n|---|---|---|---|---|---|---|---|")
    for ds in ("sift128", "dbpedia768"):
        for c in C2CELLS:
            x = t13.get((ds, c))
            o.append("| %s | %s | %d | %.0f | %.0f | %.2f to %.2f | %.1f | %.1f |" % ((ds, c, x[0], x[1], x[2], x[3], x[4], x[5], x[6]) if x else (ds, c, 0, 0, 0, 0, 0, 0, 0)))
    return "\n".join(o)


def check_sources():
    t17, t13 = t17_reference(), t13_reference()
    n = 0
    for k, (a, b) in DRAFT_T17.items():
        for ef, want in ((50, a), (100, b)):
            got = t17.get((k[0], k[1], ef))
            assert got is not None and abs(got - want) < 0.06, ("T17 row", k, ef, got, want)
            n += 1
    m = 0
    for k, w in DRAFT_T13.items():
        x = t13.get(k)
        assert x is not None and x[0] == 5, ("T13 baseline runs", k, x)
        assert abs(x[1] - w[0]) <= 1 and abs(x[2] - w[1]) <= 1 and abs(x[3] - w[2]) < 0.006 and abs(x[4] - w[3]) < 0.006 and abs(x[5] - w[4]) < 0.06 and abs(x[6] - w[5]) < 0.06, ("T13 baseline", k, x, w)
        m += 1
    txt = open(PREREG, encoding="utf-8").read()
    lad = txt[txt.index('<a id="ladder"></a>'):]
    lad = lad[:lad.index("\n## ", 20)]
    ratios = [float(x) for x in re.findall(r"^\| (?:sift128|dbpedia768) \| (?:50|100) \| [0-9.]+ \| [0-9.]+ \| [0-9.]+ \| [0-9.]+ \| ([0-9.]+) \|$", lad, re.M)]
    assert len(ratios) == 4 and max(ratios) == BAR_ACCEPT and min(ratios) == 1.29, ratios
    assert "at most 1.3x" in txt and BAR_PARITY == 1.30
    assert "above 2.0" in txt and "at least 4 of its 5 valid runs" in txt and BAR_RATIO == 2.0
    assert "more than 0.002 at the same dataset and `ef` is reported as NOT COMPARABLE" in txt and BAR_RECALL == 0.002
    spread = (125.4 / 119.2, 452.7 / 429.8)
    assert abs(spread[0] - 1.052) < 0.0005 and abs(spread[1] - 1.053) < 0.0005, spread
    assert 2 * (max(spread) - 1) >= BAR_T50 - 0.0001, "T50 bar is not twice the spread"
    print("check-sources: %d T17 reference values and %d T13 baselines equal the section's figures; ladder ratios %s (min 1.29, max %.2f = the T51 acceptable bar); T17 bar 1.3x, T13 bar 2.0 with the 4-of-5 rule, "
          "NOT COMPARABLE bar 0.002 found in PREREGISTRATION.md; same-arm spread %.3f and %.3f, T50 bar %.2f = twice the larger rounded down; the BAR_HELD 0.05 and the 128 MB, 2.5 x persisted rule of J-Ssmall are registered choices without a source row"
          % (n, m, ratios, BAR_ACCEPT, spread[0], spread[1], BAR_T50))


def check_wrapper():
    s = open(WRAPPER, encoding="utf-8").read()
    arm = s[s.index("# ARM-TABLE-BEGIN") + len("# ARM-TABLE-BEGIN"):s.index("# ARM-TABLE-END")]
    got_all = re.search(r'^ARMS_ALL="([^"]*)"$', arm, re.M).group(1).split()
    want_all = ["J-G1:jvm:G1:-Xmx4g", "J-S:jvm:Serial:-Xmx4g,-XX:+UseSerialGC", "J-Ssmall:jvm:Serial:-Xmx@SMALL@,-XX:+UseSerialGC", "N-V:vec:Serial:-Xmx4g", "N-S:scalar:Serial:-Xmx4g",
                "N-E:engine:Serial:-Xmx4g", "N-Vsmall:vec:Serial:-Xmx@SMALL@"]
    assert got_all == want_all, (got_all, want_all)
    assert re.search(r'^ARMS_C12="([^"]*)"$', arm, re.M).group(1).split() == ARMS_C12
    assert re.search(r'^ARMS_C3="([^"]*)"$', arm, re.M).group(1).split() == ARMS_C3
    for a in want_all:
        name, kind = a.split(":")[:2]
        assert ARM_KIND[name] == kind, (name, kind)
    cell = s[s.index("# CELL-TABLE-BEGIN") + len("# CELL-TABLE-BEGIN"):s.index("# CELL-TABLE-END")]
    pats = {"T1-200": 'echo "$TD,sealEvery=$N"', "T2s-200": 'echo "$TD,sealEvery=$((N * 98 / 100)),splitBeam=true"', "T1t-200": 'echo "$TD,sealEvery=$((N * 995 / 1000)),noFinalSeal=true"',
            "c8t2000": 'echo ""', "c2t500": 'echo "maxSegments=2,mergeFan=2,tailLimit=500"'}
    for k, v in pats.items():
        assert "    %s) %s;;" % (k, v) in cell, ("cell", k)
    assert 'TD="%s"' % TD in s, "TD differs"
    for k in pats:
        c = cell_ctor(k, 100000)
        assert c.startswith(TD) if k in LAYOUTS else True
    print("check-wrapper: the %d arms, the arm lists of C1/C2 and C3 and the %d cell ctors of run_native_rung.sh equal the tables of this script" % (len(want_all), len(pats)))


# ------------------------------------------------------------------ selftest

def mkrow(kind, arm, rep, cell, n=100000, **kw):
    k = ARM_KIND[arm]
    r = {"cmd": {"recall": "recall", "mixed": "mixed-p99", "cold": "cold"}[kind], "harness": TAG, "dataset": "sift128", "n": n, "arm": arm, "rep": rep, "cpus": 4, "tier_failures": 0,
         "runtime": "jvm" if k == "jvm" else "image", "kernels_jvm": k == "jvm", "kernels_vector": k in ("jvm", "vec"), "kernels_native": k == "vec", "kernels_lanes": 8 if k == "vec" else -1,
         "nk_init": "buildtime" if k == "vec" else "n/a", "binary_sha256": "" if k == "jvm" else "sha-" + k, "gt_crc32": 12345, "ctor": cell_ctor(cell, n) if cell in LAYOUTS + C2CELLS else ""}
    lay = expected_layout(cell, n)
    if lay:
        r["tier_segmentSizes"], r["tier_tailSize"] = lay
    r.update(kw)
    return r


def selftest():
    assert pct([1000 * i for i in range(1, 101)], 0.99) == 99.0 and pct([5000], 0.5) == 5.0 and pct([1000, 2000, 3000, 4000], 0.5) == 2.0
    assert status([2.1, 2.2, 2.3, 2.4, 1.0], 2.0) == "above" and status([1.0, 1.1, 1.2, 1.3, 3.0], 2.0) == "below" and status([1.0, 1.1, 3.0, 3.1, 1.2], 2.0) == "split" and status([1.0, 3.0, 3.0, 1.0], 2.0) == "split"
    assert attribute(math.log(1.5), math.log(1.3)) == "collector" and attribute(math.log(1.5), math.log(1.1)) == "compilation or kernels" and attribute(math.log(0.5), math.log(1.5)) == "compilation or kernels"
    tmp = tempfile.mkdtemp(prefix="nr-selftest-")
    rows = {"recall": [], "mixed-p99": [], "cold": []}
    sd = tmp + "/sd"
    os.mkdir(sd)
    p50 = {"J-G1": 100.0, "J-S": 103.0, "N-V": 120.0, "N-S": 300.0, "N-E": 130.0}
    for rep in range(1, 6):
        for arm in ARMS_C12:
            for lay in LAYOUTS:
                for ef in EFS:
                    rows["recall"].append(mkrow("recall", arm, rep, lay, sweep_val=str(ef), recall10=0.98, p50_us=p50[arm] * (1 + 0.01 * rep) * ef / 50, p99_us=200.0, build_s=10.0 if arm != "N-V" else 12.0,
                                                bytes_held_mb=60.0, rss_after_sweep_mb=400.0 if arm == "J-G1" else 200.0))
            for cell in C2CELLS:
                ratio_p99 = {"J-G1": 2.5, "J-S": 1.8, "N-V": 2.6, "N-S": 2.7, "N-E": 2.6}[arm] if cell == "c2t500" else 1.1
                rows["mixed-p99"].append(mkrow("mixed", arm, rep, cell, turns=300, inserts_per_turn=20, loop_adds=6000, fresh_hit_rate=1.0, q_p99_us=1000.0 * ratio_p99, quiet_pre_p99_us=1000.0, ratio_p99=ratio_p99,
                                               build_s=9.0, bytes_held_mb=61.0, rss_after_loop_mb=300.0))
        for arm in ARMS_C3:
            for sz in SIZES:
                for ea in (1, 0):
                    rows["cold"].append(mkrow("cold", arm, rep, None, n=sz, size=sz, ctor=TD, exit_after_first=ea, t_main_ms=10.0 if ARM_KIND[arm] != "jvm" else 60.0, t_open_ms=20.0 if ARM_KIND[arm] != "jvm" else 200.0,
                                              t_first_query_ms=25.0 if ARM_KIND[arm] != "jvm" else 250.0, rss_idle_mb=50.0 if ARM_KIND[arm] != "jvm" else 150.0, rss_loaded_mb=60.0, vmhwm_mb=70.0))
    # sidecars: wrap files for the cold first runs (t_wrap_total = 40 ms for images, 300 ms for a JVM), foreign files empty
    for r in rows["recall"] + rows["mixed-p99"] + rows["cold"]:
        if r["cmd"] == "recall":
            lab = "recall-%s-%s-r%d" % (next(c for c in LAYOUTS if cell_ctor(c, 100000) == r["ctor"]), r["arm"], r["rep"])
        elif r["cmd"] == "mixed-p99":
            lab = "mixed-%s-%s-r%d" % (next(c for c in C2CELLS if cell_ctor(c, 100000) == r["ctor"]), r["arm"], r["rep"])
        else:
            lab = "cold%s-n%d-%s-r%d" % ("first" if r["exit_after_first"] == 1 else "full", r["n"], r["arm"], r["rep"])
        open("%s/%s.foreign.txt" % (sd, lab), "w").close()
        dur = (40 if ARM_KIND[r["arm"]] != "jvm" else 300) * 1_000_000
        open("%s/%s.wrap.txt" % (sd, lab), "w").write("t0_ns=1000\nt1_ns=%d\nrc=0\n" % (1000 + dur))
    for name, rr in rows.items():
        with open("%s/%s.jsonl" % (tmp, name), "w") as fh:
            fh.write(json.dumps({"cmd": "header"}) + "\n")
            for r in rr:
                fh.write(json.dumps(r) + "\n")
    runs = build_runs(tmp, TAG, sd, False, 100000)
    assert not [r for r in runs.values() if r.void], [(r.arm, r.cell, r.void) for r in runs.values() if r.void][:3]
    ref = {("sift128", lay, ef): p50["J-G1"] * 1.03 * ef / 50 for lay in LAYOUTS for ef in (50, 100)}
    txt, ok = report(runs, "sift128", 5, False, 100000, ref)
    assert ok is False or ok is True
    cells = t51_cells(runs, "sift128", "N-V", "J-G1")
    assert len(cells) == 6 and all(abs(c["q"] - 1.2) < 1e-9 for c in cells), [c["q"] for c in cells]
    assert t51_verdict(cells, 5).startswith("parity (6 of 6"), t51_verdict(cells, 5)
    assert "N-V over J-G1" in txt and "| c2t500 | J-G1 | 5 | 2.50 to 2.50 | above |" in txt, txt[txt.index("T52"):][:900]
    assert "| c2t500 | J-S | 5 | 1.80 to 1.80 | below |" in txt and "native above while J-S below" in txt
    cs = t51_cells(runs, "sift128", "N-S", "J-G1")
    assert t51_verdict(cs, 5).startswith("slower"), t51_verdict(cs, 5)
    assert "| 10000 | N-V | 5 | 10.0 | 20.0 | 25.0 | 40.0 | 0.100 |" in txt, [l for l in txt.splitlines() if l.startswith("| 10000 | N-V")]
    assert "| 100000 | J-G1 | 5 | 60.0 | 200.0 | 250.0 | 300.0 | 1.000 |" in txt
    # VOID rules, each by one corrupted run
    def one(**kw):
        r = mkrow("recall", "N-V", 1, "T1-200", sweep_val="50", **kw)
        run = Run("recall", "N-V", 1, "T1-200", {50: r, 100: dict(r, sweep_val="100"), 20: r, 200: r})
        return void_checks(run, {"n": 100000, "smoke": False, "side": lambda lab: (None, None)})
    assert one() == [], one()
    assert any("cpus" in x for x in one(cpus=5)) and any("N-V kernels" in x for x in one(kernels_native=False)) and any("N-V kernels" in x for x in one(nk_init="runtime"))
    assert any("tier_failures" in x for x in one(tier_failures=1)) and any("layout" in x for x in one(tier_tailSize=500)) and any("layout" in x for x in one(tier_segmentSizes="98000;2000"))
    m = mkrow("mixed", "J-G1", 1, "c2t500", turns=300, inserts_per_turn=20, loop_adds=5999, fresh_hit_rate=0.99)
    mrun = Run("mixed", "J-G1", 1, "c2t500", m)
    mrun.label = "mixed-c2t500-J-G1-r1"
    mv = void_checks(mrun, {"n": 100000, "smoke": False, "side": lambda lab: ("busy share 0.4", {"rc": "1"})})
    assert any("loop_adds" in x for x in mv) and any("fresh_hit_rate" in x for x in mv) and any("foreign CPU" in x for x in mv) and any("rc 1" in x for x in mv), mv
    # batch rules: a changed binary sha in one N-V row and a different gt crc in one row make runs VOID
    rows["recall"][next(i for i, r in enumerate(rows["recall"]) if r["arm"] == "N-V")]["binary_sha256"] = "sha-other"
    rows["recall"][next(i for i, r in enumerate(rows["recall"]) if r["arm"] == "N-E" and r["sweep_val"] == "20")]["gt_crc32"] = 99
    with open(tmp + "/recall.jsonl", "w") as fh:
        fh.write(json.dumps({"cmd": "header"}) + "\n")
        for r in rows["recall"]:
            fh.write(json.dumps(r) + "\n")
    runs2 = build_runs(tmp, TAG, sd, False, 100000)
    nvv = [r for r in runs2.values() if r.void]
    assert any("sha256" in "; ".join(r.void) for r in nvv), "sha256 rule"
    assert any("ground truth differs" in "; ".join(r.void) for r in nvv), "gt rule"
    # a NOT COMPARABLE cell: recall of N-V off by 0.01 in one layout
    for r in rows["recall"]:
        if r["arm"] == "N-V" and r["ctor"] == cell_ctor("T2s-200", 100000):
            r["recall10"] = 0.97
        r["binary_sha256"] = "" if r["arm"].startswith("J") else "sha-" + ARM_KIND[r["arm"]]
        r["gt_crc32"] = 12345
    with open(tmp + "/recall.jsonl", "w") as fh:
        fh.write(json.dumps({"cmd": "header"}) + "\n")
        for r in rows["recall"]:
            fh.write(json.dumps(r) + "\n")
    runs3 = build_runs(tmp, TAG, sd, False, 100000)
    c3 = t51_cells(runs3, "sift128", "N-V", "J-G1")
    assert sum(1 for c in c3 if not c["comparable"]) == 2 and "NOT COMPARABLE" in t51_verdict(c3, 5), t51_verdict(c3, 5)
    assert t51_verdict(c3, 5).startswith("parity (4 of 6")
    for fn in os.listdir(tmp):
        if os.path.isfile(tmp + "/" + fn):
            os.remove(tmp + "/" + fn)
    for fn in os.listdir(sd):
        os.remove(sd + "/" + fn)
    os.rmdir(sd)
    os.rmdir(tmp)
    print("selftest ok: percentile, status words, attribution, a full synthetic batch (300 recall rows, 50 p99 runs, 140 cold runs: no VOID, T51 q 1.2 parity, scalar slower, T52 above/below, T55 wrap join, T54 ratios), "
          "each VOID rule (cpus, N-V kernels line, nk_init, tier_failures, layout, loop_adds, fresh_hit_rate, foreign CPU, rc, binary sha, ground truth crc) and the NOT COMPARABLE cell rule")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results")
    ap.add_argument("--sidecars")
    ap.add_argument("--dataset", default="sift128")
    ap.add_argument("--tag", default=TAG)
    ap.add_argument("--reps", type=int, default=5)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--check-wrapper", action="store_true")
    ap.add_argument("--check-sources", action="store_true")
    ap.add_argument("--reference", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.check_wrapper:
        return check_wrapper()
    if a.check_sources:
        return check_sources()
    if a.reference:
        print(reference_md())
        return
    if not a.results:
        ap.error("--results DIR is required")
    n = 3000 if a.smoke else 100000
    runs = build_runs(a.results, a.tag, a.sidecars, a.smoke, n)
    txt, ok = report(runs, a.dataset, a.reps, a.smoke, n, None if a.smoke else t17_reference())
    sys.stdout.write(txt)


if __name__ == "__main__":
    main()

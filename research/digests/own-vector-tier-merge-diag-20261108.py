#!/usr/bin/env python3
"""own-vector-tier-merge-diag-20261108.py: scores rules T30 to T37 (PREREGISTRATION.md, "Tier merge latency diagnostic") from the result files of the group tier-merge-diag.

Run (prints markdown on stdout, writes nothing, starts nothing):
  uv run --no-project python -I research/own-vector-tier-merge-diag-20261108.py [--results PATH] [--tag TAG] [--diagdir DIR] [--smoke]
  ... --selftest         synthetic trace, task log, GC log and frequency log with answers computed by brute force; the rule logic on synthetic runs
  ... --crosscheck       the 16 long rows of the layout lane (results/mixed.jsonl, fix7) rescored with THIS code's windows, compared string for string with the two tables of
                         research/tier-merge-latency-diagnostic-DRAFT-20261108.md and with the T18 ratio column of research/own-vector-t17-t20-layout-20261108.md
  ... --check-wrapper    the arm table of tier-merge-diag/run_diag.sh (between ARM-TABLE-BEGIN and ARM-TABLE-END) equals the table of this script

Reads, never writes: results-tier-merge-diag-v2/mixed.jsonl (attempt 2, rows tagged own-vector-20261107-fix10me; attempt 1, tag fix10md, was all VOID and is only counted in one line), the trace, GC log, frequency log and foreign-load file next to it. The rules
are implemented as registered; where the registered text leaves a point open the choice is named in a comment starting with READING and printed in the report footer.
Definitions as registered: percentile = sorted[ceil(p x n) - 1]; IN-MERGE = overlaps a kind-2 task within 200 us; CLEAN-STEADY = overlaps no seal and no merge within 200 us and
starts at least 1.0 s after the end of the last task; PUBLISH WINDOW = from 5 ms before to 500 ms after the end stamp of a kind-2 task; POST-PUBLISH = starts more than 200 us
and at most 500 ms after the end stamp of a kind-2 task and overlaps no task; BIG MERGE = kind-2 task with at least 0.5 n rows. The GC-log parser and clock calibration are the
ones of src/harness/tier_p99_report.py (the same shared piece as the T21 scorer)."""
import argparse
import bisect
import json
import math
import os
import re
import statistics
import sys
import tempfile

sys.dont_write_bytecode = True  # an import must not write a __pycache__ file into the study
BENCH = "$REPOS/humemai/arcadedb-embedded-python/.notes/bench"
STUDY = BENCH + "/repros/own-vector-20261107"
B = "$BUILD_SCRATCH/own-vector-20261107"
sys.path.insert(0, STUDY + "/src/harness")  # python -I leaves the script's directory off the path
import tier_p99_report as P  # noqa: E402  (GC log parser, clock calibration, interval merge)

TAG = "own-vector-20261107-fix10me"
RESULTS = B + "/results-tier-merge-diag-v2/mixed.jsonl"
DIAGD = B + "/tier-merge-diag-v2"
TAG1 = "own-vector-20261107-fix10md"  # attempt 1
RESULTS1 = B + "/results-tier-merge-diag/mixed.jsonl"
WRAPPER = STUDY + "/tier-merge-diag/run_diag.sh"
DRAFT = BENCH + "/research/tier-merge-latency-diagnostic-DRAFT-20261108.md"
DIGEST = BENCH + "/research/own-vector-t17-t20-layout-20261108.md"
LAYOUT_RESULTS = B + "/results/mixed.jsonl"
LAYOUT_DIR = B + "/layout"
TOL = 200_000  # ns, the tolerance of T14 and T18
NPOS = 100000

TDC = "tailLimit=1000000000,tailAgeMs=0,maxSegments=1000000,mergeRatePerSec=0"
LB = "mergeFan=2,mergeRatePerSec=0,mergeAll=true"
MX = "maxSegments=2,%s,mergeTriggerRatio=0.10,tailLimit=2000" % LB
# arm: (ctor, turns, insert rate (0 = unpaced), extra Bench args, kind, expected cfg_ columns)
ARMS = {
    "m0": (MX, 3000, 400, "", "m", {"cfg_buildThreads": 3}),
    "d400": (TDC + ",mergeAll=true", 3000, 400, "--dryInserts 1", "d", {"cfg_buildThreads": 3}),
    "d4000": (TDC + ",mergeAll=true", 3000, 4000, "--dryInserts 1", "d", {"cfg_buildThreads": 3}),
    "d0": (TDC + ",mergeAll=true", 3000, 0, "--dryInserts 1", "d", {"cfg_buildThreads": 3}),
    "st1": (TDC + ",mergeAll=true", 300, 400, "", "s", {"cfg_buildThreads": 3}),
    "st2": (TDC + ",sealEvery=%d" % (NPOS * 9 // 10), 300, 400, "", "s", {"cfg_buildThreads": 3}),
    "m0bt2": (MX + ",buildThreads=2", 3000, 400, "", "m", {"cfg_buildThreads": 2}),
    "m0bt6": (MX + ",buildThreads=6", 3000, 400, "", "m", {"cfg_buildThreads": 6}),
}
ORDER = ["m0", "d400", "d4000", "d0", "st1", "st2", "m0bt2", "m0bt6"]
CFG_M = {"cfg_mergeTriggerRatio": 0.10, "cfg_maxSegments": 2, "cfg_mergeFan": 2, "cfg_mergeRatePerSec": 0, "cfg_tailLimit": 2000}
CFG_TD = {"cfg_maxSegments": 1000000, "cfg_tailLimit": 1000000000, "cfg_tailAgeMs": 0, "cfg_mergeRatePerSec": 0}
READINGS = []  # footer: every point the registered text leaves open


def reading(s):
    if s not in READINGS:
        READINGS.append(s)


# ------------------------------------------------------------------------------------------------ basics
def pct(v, p):
    s = sorted(v)
    return s[max(0, math.ceil(p * len(s)) - 1)]


def med(x):
    x = [a for a in x if a is not None]
    return statistics.median(x) if x else None


def us(ns):
    return ns / 1000.0


def f2(x):
    return "na" if x is None else "%.2f" % x


def f0(x):
    return "na" if x is None else "%.0f" % x


class Iv:
    """sorted intervals (ends non-decreasing: the worker runs one task at a time) with the overlap test of the draft's gen.py: an interval counts when end + tol > t0 and start - tol < t1"""

    def __init__(self, iv):
        self.iv = sorted(iv)
        self.ends = [e for _s, e in self.iv]

    def hit(self, t0, t1, tol=TOL):
        j = bisect.bisect_left(self.ends, t0 - tol + 1)
        return j < len(self.iv) and self.iv[j][0] - tol < t1

    def overlap_ns(self, s, e):
        """total length of the (disjoint) intervals inside [s, e]"""
        tot = 0
        for a, b in self.iv:
            lo, hi = max(a, s), min(b, e)
            if hi > lo:
                tot += hi - lo
        return tot


def ints(s):
    return [int(x) for x in str(s).split(";") if x != ""] if s is not None else []


def tasks_of(row):
    k, s, e, r = (ints(row.get(c)) for c in ("tier_taskKinds", "tier_taskStartNs", "tier_taskEndNs", "tier_taskRows"))
    return list(zip(k, s, e, r))


def windows(Q, tasks, n, tol=TOL):
    """Q: sorted [(t0, dur, turn)] of loop queries; tasks: [(kind, start, end, rows)]. Returns one tag per query: in | task (a seal only) | clean | post | other,
    and the PUBLISH WINDOW maxima (ns) of every big merge (None when no query starts in the window)"""
    mi = Iv([(s, e) for k, s, e, _r in tasks if k == 2])
    al = Iv([(s, e) for _k, s, e, _r in tasks])
    ends = sorted(e for _k, _s, e, _r in tasks)
    mends = sorted(e for k, _s, e, _r in tasks if k == 2)
    tags = []
    for t0, d, _turn in Q:
        t1 = t0 + d
        if mi.hit(t0, t1, tol):
            tags.append("in")
        elif al.hit(t0, t1, tol):
            tags.append("task")
        else:
            i = bisect.bisect_right(ends, t0) - 1
            j = bisect.bisect_right(mends, t0 - tol) - 1
            if i < 0 or t0 - ends[i] >= 1_000_000_000:
                tags.append("clean")
            elif j >= 0 and t0 - mends[j] <= 500_000_000:
                tags.append("post")
            else:
                tags.append("other")
    t0s = [q[0] for q in Q]
    pub = []
    for k, _s, e, r in sorted(tasks, key=lambda x: x[2]):
        if k == 2 and r >= 0.5 * n:
            a, b = bisect.bisect_left(t0s, e - 5_000_000), bisect.bisect_right(t0s, e + 500_000_000)
            pub.append(max((Q[i][1] for i in range(a, b)), default=None))
    return tags, pub


def status(vals, thr, n_ok=4):
    """T13 words over the given values: above = at least n_ok above thr, below = at least n_ok at or below, else split"""
    a = sum(1 for v in vals if v is not None and v > thr)
    b = sum(1 for v in vals if v is not None and v <= thr)
    return "above" if a >= n_ok else "below" if b >= n_ok else "split"


# ------------------------------------------------------------------------------------------------ files
def load_rows(path, tag):
    out = {}
    if not os.path.exists(path):
        return out, 0
    sup = 0
    for line in open(path, encoding="utf-8"):
        if not line.strip():
            continue
        r = json.loads(line)
        if r.get("harness") != tag or r.get("p99_mode") != 1:
            continue
        k = (r.get("arm"), r.get("rep"))
        if k in out:
            sup += 1  # T30: a VOID run is rerun under the same rep number: the later row counts
        out[k] = r
    return out, sup


def read_freq(path):
    s = []
    if not os.path.exists(path):
        return s
    for line in open(path, encoding="utf-8"):
        if line.startswith("#") or not line.strip():
            continue
        p = line.strip().split(",")
        try:
            s.append((int(p[0]), [int(x) for x in p[1:5]]))
        except ValueError:
            pass
    return s


def freq_stats(vals):
    return (sum(vals) / len(vals), pct(vals, 0.10)) if vals else None


# ------------------------------------------------------------------------------------------------ one run
def analyse(row, smoke):
    a = row["arm"]
    spec = ARMS[a]
    turns_exp = spec[1] if not smoke else min(spec[1], 30)
    tr = P.load_trace(row["trace_path"]) if row.get("trace_path") and os.path.exists(row["trace_path"]) else None
    void = []
    R = {"arm": a, "rep": row["rep"], "row": row}
    q99, q50 = row["quiet_pre_p99_us"], row["quiet_pre_p50_us"]
    R["q99"], R["q50"] = q99, q50
    if tr is None:
        return dict(R, void=["trace file missing"])
    Q = sorted((x[0], x[1], x[3]) for x in tr["loop"])
    n = row["n"]
    T = tasks_of(row)
    tags, pub = windows(Q, T, n)
    d_all = [q[1] for q in Q]
    inm = [Q[i][1] for i, t in enumerate(tags) if t == "in"]
    clean = [Q[i][1] for i, t in enumerate(tags) if t == "clean"]
    post = [Q[i][1] for i, t in enumerate(tags) if t == "post"]
    R.update(n_in=len(inm), n_cl=len(clean), n_post=len(post), n_loop=len(Q))
    R["p99_loop"], R["p50_loop"] = us(pct(d_all, 0.99)), us(pct(d_all, 0.5))
    R["p99_in"] = us(pct(inm, 0.99)) if inm else None
    R["p99_cl"] = us(pct(clean, 0.99)) if len(clean) >= 100 else None
    R["p50_cl"] = us(pct(clean, 0.5)) if len(clean) >= 100 else None
    R["p99_post"] = us(pct(post, 0.99)) if len(post) >= 100 else None
    R["F_total"] = R["p99_in"] / q99 if R["p99_in"] else None
    R["F_clean"] = R["p99_cl"] / q99 if R["p99_cl"] else None
    R["F_merge"] = R["p99_in"] / R["p99_cl"] if (R["p99_in"] and R["p99_cl"] and len(inm) >= 100) else None
    R["F_pace"] = R["p99_loop"] / q99
    R["swap"] = R["p99_post"] / R["p99_cl"] if (R["p99_post"] and R["p99_cl"]) else None
    cl = R["p99_cl"]
    R["pub_mult"] = [us(m) / cl if (m is not None and cl) else None for m in pub]
    R["pub_med"] = med(R["pub_mult"])
    for k, lo in (("b0", 0), ("b1", 100), ("b2", 200)):
        v = [q[1] for q in Q if lo <= q[2] < lo + 100]
        R[k + "_p99"], R[k + "_p50"] = (us(pct(v, 0.99)), us(pct(v, 0.5))) if v else (None, None)
    L0, L1 = int(row.get("loop_t0_ns", 0)), int(row.get("loop_t1_ns", 0))
    loopt = [t for t in T if t[2] >= L0 and t[1] <= L1]
    mer = [(s, e) for k, s, e, _r in loopt if k == 2]
    R.update(n_merges=len(mer), merge_s=sum(e - s for s, e in mer) / 1e9, merge_max_s=max([(e - s) / 1e9 for s, e in mer] or [0.0]),
             merge_share=(sum(e - s for s, e in mer) / 1e9) / row["loop_s"] if row.get("loop_s") else None,
             busy=row.get("loop_cores_busy"), bp=row.get("loop_backpressureWaits"), cpu_s=row.get("loop_cpu_s"), loop_merges=row.get("loop_merges"))
    # GC log: pauses on the nanoTime clock
    gl = row.get("gclog_path") or ""
    R.update(cal_ok=False, gc_in_ms=None, gc_oth_ms=None, gc_share=None, gc_max_ms=None, slow_in=0, slow_in_pause=0, in_pause=0, in_nopause=0, slow_in_nopause=0)
    if gl and os.path.exists(gl) and os.path.getsize(gl) > 0:
        raw = P.parse_gclog(gl)
        cal = P.calibrate(P.marks_of(row), raw)
        R["cal_ok"] = cal is not None and cal[1] >= 0
        R["cal"] = cal
        if R["cal_ok"]:
            gm, om = [], []
            for p in raw:
                s, e = P.iv_of(p, cal[3])
                (gm if p["kind"] in ("gc", "spgc") else om).append((s + cal[0], e + cal[0]))
            gm, om = [tuple(x) for x in P.merge_iv(gm)], [tuple(x) for x in P.merge_iv(om)]
            allp = Iv([tuple(x) for x in P.merge_iv(gm + om)])
            GM, OM = Iv(gm), Iv(om)
            col = sum(GM.overlap_ns(s, e) for s, e in mer) / 1e6
            oth = sum(OM.overlap_ns(s, e) for s, e in mer) / 1e6
            R["gc_in_ms"], R["gc_oth_ms"] = col, oth
            R["gc_share"] = (col + oth) / (R["merge_s"] * 1000.0) if R["merge_s"] > 0 else None
            R["gc_max_ms"] = max([p["dur"] / 1e6 for p in raw] or [0.0])
            thr = 2.0 * pct(sorted(x[1] for x in tr["pre"]), 0.99)
            for i, t in enumerate(tags):
                if t != "in":
                    continue
                t0, d, _turn = Q[i]
                ov, slow = allp.hit(t0, t0 + d), d > thr
                R["in_pause"] += ov
                R["slow_in"] += slow
                R["slow_in_pause"] += slow and ov
                R["in_nopause"] += not ov
                R["slow_in_nopause"] += slow and not ov
    # frequency log (P4), on the same clock
    fs = read_freq(row["trace_path"].replace(".trace.csv", ".freq.csv"))
    R["freq"] = None
    if fs:
        mi_iv = Iv(mer) if mer else None
        al = Iv([(s, e) for _k, s, e, _r in T])
        ends = sorted(e for _k, _s, e, _r in T)
        pre, inmv, cleanv, loopv = [], [], [], []
        for t, vals in fs:
            if int(row.get("pre_t0_ns", 0)) <= t <= int(row.get("pre_t1_ns", 0)):
                pre += vals
            if L0 <= t <= L1:
                loopv += vals
                if mi_iv is not None and mi_iv.hit(t, t, 0):
                    inmv += vals
                elif not al.hit(t, t, TOL):
                    i = bisect.bisect_right(ends, t) - 1
                    if i < 0 or t - ends[i] >= 1_000_000_000:
                        cleanv += vals
        R["freq"] = {"pre": freq_stats(pre), "in": freq_stats(inmv), "clean": freq_stats(cleanv), "loop": freq_stats(loopv)}
    # ---- T30 VOID checks
    def eq(col, want):
        v = row.get(col)
        if v is None or abs(float(v) - float(want)) > 1e-9:
            void.append("%s %s, expected %s" % (col, v, want))
    if row.get("tier_failures") != 0:
        void.append("tier_failures %s" % row.get("tier_failures"))
    if row.get("cpus") != 4:
        void.append("cpus %s (cpus expected 4)" % row.get("cpus"))
    pre_n, post_n = len(tr["pre"]), len(tr["post"])
    if not smoke and (pre_n != 3000 or post_n != 3000):
        void.append("trace has %d pre and %d post lines, expected 3000 and 3000" % (pre_n, post_n))
    if smoke and (pre_n != row.get("quiet_pre_n") or post_n != row.get("quiet_post_n")):
        void.append("trace pre/post lines %d/%d differ from the row's quiet_pre_n/quiet_post_n" % (pre_n, post_n))
    if len(Q) != turns_exp * 4 or row.get("turns") != turns_exp:
        void.append("trace has %d loop lines and the row says turns %s, expected turns %d (x 4 lines)" % (len(Q), row.get("turns"), turns_exp))
    if not R["cal_ok"]:
        void.append("GC log missing or its clock calibration window is negative (%s)" % (R.get("cal"),))
    eq("insert_rate", spec[2])
    eq("loop_stats_after_settle", 1)
    if row.get("settle_ms") is None or row.get("settle_ms_max") is None or row["settle_ms"] >= row["settle_ms_max"]:
        void.append("the settle timed out (settle_ms %s of %s)" % (row.get("settle_ms"), row.get("settle_ms_max")))
    for k, v in spec[5].items():
        eq(k, v)
    for k, v in (CFG_M if spec[4] == "m" else CFG_TD).items():
        eq(k, v)
    if spec[4] == "d":
        eq("dry_inserts", 1)
        eq("loop_adds", 0)
    else:
        eq("dry_inserts", 0)
        eq("loop_adds", turns_exp * 20)
        eq("fresh_hit_rate", 1.0)
    if spec[4] == "m" and (row.get("loop_bigMerges") or 0) < 3:
        void.append("loop_bigMerges %s, expected at least 3" % row.get("loop_bigMerges"))
    if spec[4] == "s":
        eq("loop_seals", 0)
        eq("loop_merges", 0)
        eq("tier_start_segments", 1 if a == "st1" else 2)
    fl = row["trace_path"].replace(".trace.csv", ".foreign.txt")
    if not os.path.exists(fl):
        void.append("the wrapper's foreign-load file is missing")
    elif os.path.getsize(fl) > 0:
        void.append("foreign load on cores 8-11: " + open(fl).read().strip())
    R["void"] = void
    R["nokeepup"] = spec[4] == "m" and (row.get("loop_backpressureWaits") or 0) > 0
    return R


# ------------------------------------------------------------------------------------------------ rules
def valid(runs, a):
    return [r for r in runs if r["arm"] == a and not r["void"]]


def verdicts(runs, smoke_note=""):
    """returns (lines, outcome info). Every rule is evaluated only on valid runs; fewer than 5 valid runs in an arm = no verdict for that arm."""
    out = []
    V = {a: valid(runs, a) for a in ORDER}
    ok5 = {a: len(V[a]) >= 5 for a in ORDER}
    nv = lambda a: "%d valid of %d" % (len(V[a]), len([r for r in runs if r["arm"] == a]))
    # group median of quiet_pre p99 is applied before this point (void list); nothing more here
    res = {}
    # T31
    out.append("### T31 pacing (H-P): F_pace = loop p99 / quiet_pre p99, status against 2.0")
    st31 = {}
    for a in ("d400", "d4000", "d0"):
        v = [r["F_pace"] for r in V[a]]
        st31[a] = status(v, 2.0) if ok5[a] else "no verdict (%s)" % nv(a)
        out.append("- %s: %s; F_pace per run %s" % (a, st31[a], " ".join(f2(x) for x in v) or "none"))
    h_p = st31["d400"] == "above" and st31["d0"] == "below"
    out.append("- H-P %s (needs `d400` above AND `d0` below); `d4000` is the dose and decides nothing" % ("HOLDS" if h_p else "does not hold" if (ok5["d400"] and ok5["d0"]) else "no verdict"))
    m50 = med([r["p50_cl"] for r in V["m0"]])
    d50 = med([r["p50_loop"] for r in V["d400"]])
    if m50 and d50:
        out.append("- consistency check (reported, not decisive): median `d400` loop p50 %.1f us against median `m0` CLEAN-STEADY p50 %.1f us, ratio %.2f (within 25 percent: %s)" % (d50, m50, d50 / m50, "yes" if abs(d50 / m50 - 1) <= 0.25 else "no"))
    res["T31"] = h_p
    # T32
    out.append("### T32 state (H-S, H-L): median over the runs of the p99 over turns 0-99 (and 100-199, 200-299)")
    h_s = h_l = False
    for bk, lab in (("b0", "0-99"), ("b1", "100-199"), ("b2", "200-299")):
        def mm(a):
            v = [r[bk + "_p99"] for r in V[a] if r[bk + "_p99"] is not None]
            return (med(v), min(v), max(v)) if v else None
        d4, s1, s2 = mm("d400"), mm("st1"), mm("st2")
        if not (ok5["d400"] and ok5["st1"] and ok5["st2"] and d4 and s1 and s2):
            out.append("- turns %s: no verdict (d400 %s, st1 %s, st2 %s)" % (lab, nv("d400"), nv("st1"), nv("st2")))
            continue
        f_ins, f_seg = s1[0] / d4[0], s2[0] / s1[0]
        sep_ins, sep_seg = s1[1] > d4[2], s2[1] > s1[2]
        hs, hl = f_ins >= 1.3 and sep_ins, f_seg >= 1.3 and sep_seg
        out.append("- turns %s: F_ins (st1/d400) %.2f ranges %s; F_seg (st2/st1) %.2f ranges %s; H-S %s, H-L %s" % (lab, f_ins, "disjoint" if sep_ins else "overlap", f_seg, "disjoint" if sep_seg else "overlap", "holds" if hs else "no", "holds" if hl else "no"))
        if bk == "b0":
            h_s, h_l = hs, hl
    cl = med([r["p99_cl"] for r in V["m0"]])
    d4l = med([r["p99_loop"] for r in V["d400"]])
    out.append("- F_state (median `m0` CLEAN-STEADY p99 / median `d400` loop p99): %s (printed, decides nothing)" % (f2(cl / d4l) if cl and d4l else "na"))
    out.append("- a factor that holds in turns 0-99 and not in 100-199 and 200-299 is a warm-up effect (T21) and is called so: read the three lines above")
    res["T32"] = h_s or h_l
    # T33
    out.append("### T33 the claim: is the in-merge excess merge-specific? (valid, keeping-up `m0` runs)")
    keep = [r for r in V["m0"] if not r["nokeepup"]]
    reading("T33, T35, T36 count 'at least 4 of 5' as at least 4 eligible runs (valid and keeping up); with fewer than 4 eligible runs the rule gives no verdict; T30 says an arm needs 5 valid runs")
    t33 = "no verdict (%s, %d keeping up)" % (nv("m0"), len(keep))
    if ok5["m0"] and len(keep) >= 4:
        fm = [r["F_merge"] for r in keep]
        ft = [r["F_total"] for r in keep]
        ge13 = sum(1 for x in fm if x is not None and x >= 1.3)
        le10 = sum(1 for x in fm if x is not None and x <= 1.0)
        if ge13 >= 4 and med(fm) >= med(ft) / 2.0:
            t33 = "merge-specific"
        elif le10 >= 4:
            t33 = "not merge-specific"
        else:
            t33 = "split"
        out.append("- F_merge per run %s; F_total per run %s; median F_merge %s, median F_total/2 %s" % (" ".join(f2(x) for x in fm), " ".join(f2(x) for x in ft), f2(med(fm)), f2(med(ft) / 2.0 if med(ft) else None)))
    out.append("- T33 verdict: **%s**" % t33)
    if t33 == "split":
        out.append("- nothing is claimed; `m0` is rerun with 10 runs under a new written rule")
    res["T33"] = t33
    # T34
    out.append("### T34 dose and resource (H-C, H-B); read only if T33 is merge-specific or split")
    t34 = "not read (T33 is %s)" % t33
    if t33 in ("merge-specific", "split"):
        meds = {}
        for a in ("m0bt2", "m0", "m0bt6"):
            meds[a] = med([r["F_merge"] for r in V[a]]) if ok5[a] else None
        if None in meds.values():
            t34 = "no verdict (%s, %s, %s)" % (nv("m0bt2"), nv("m0"), nv("m0bt6"))
        else:
            b2, b3, b6 = meds["m0bt2"], meds["m0"], meds["m0bt6"]
            if b2 <= b3 <= b6 and b6 >= 1.3 * b2:
                t34 = "dose: CPU contention (H-C) supported"
            elif max(meds.values()) / min(meds.values()) <= 1.3:
                t34 = "no dose (all three medians within 1.3): the builder count is not the cause"
            else:
                t34 = "other (not monotone, or the bt6 / bt2 ratio under 1.3 with a spread above 1.3)"
            out.append("- median F_merge: bt2 %s, bt3 (m0) %s, bt6 %s" % (f2(b2), f2(b3), f2(b6)))
        out.append("- `sp3` and `sm3` were not run (P5 not built): the resource question (CPU against memory or cache) is `unsettled`")
    out.append("- T34 verdict: **%s**" % t34)
    res["T34"] = t34
    # T35
    out.append("### T35 GC and allocation (H-G): pooled over the valid, keeping-up `m0` runs")
    t35 = None
    if ok5["m0"] and len(keep) >= 4:
        slow = sum(r["slow_in"] for r in keep)
        slow_p = sum(r["slow_in_pause"] for r in keep)
        inp, inn = sum(r["in_pause"] for r in keep), sum(r["in_nopause"] for r in keep)
        rr_n = slow_p / inp if inp else None
        rr_d = sum(r["slow_in_nopause"] for r in keep) / inn if inn else None
        rr = rr_n / rr_d if (rr_n is not None and rr_d) else None
        share = slow_p / slow if slow else None
        reading("T35 relative risk: P(slow | overlaps a VM pause) over P(slow | no pause) among the IN-MERGE queries; a slow query is above 2x the run's quiet_pre p99; 'pause' = collector pauses and other safepoints, tolerance 200 us; rr undefined (no slow query outside a pause) counts as not 2.0 or more unless every slow query overlaps a pause (then infinite)")
        if rr is None and rr_n is not None and rr_d == 0 and slow_p > 0:
            rr = math.inf
        t35 = bool(share is not None and share >= 0.5 and rr is not None and rr >= 2.0)
        out.append("- slow in-merge queries %d, overlapping a VM pause %d (share %s); queries in merge %d, overlapping a pause %d; relative risk %s" % (slow, slow_p, f2(share), inp + inn, inp, f2(rr)))
        out.append("- pause ms inside merge windows per run (collector / other safepoints): %s; share of merge wall time %s; longest pause per run (ms) %s" % (
            "; ".join("%s / %s" % (f0(r["gc_in_ms"]), f0(r["gc_oth_ms"])) for r in keep), " ".join(f2(r["gc_share"]) for r in keep), " ".join(f2(r["gc_max_ms"]) for r in keep)))
    out.append("- T35 verdict: **%s**" % ("no verdict" if t35 is None else "GC explains the in-merge excess" if t35 else "GC is not the cause"))
    res["T35"] = t35
    # T36
    out.append("### T36 the swap (H-W): POST-PUBLISH p99 / CLEAN-STEADY p99, and the longest PUBLISH WINDOW query")
    t36s = t36p = None
    if ok5["m0"] and len(keep) >= 4:
        sw = [r["swap"] for r in keep]
        pm = [r["pub_med"] for r in keep]
        t36s = sum(1 for x in sw if x is not None and x >= 1.3) >= 4
        t36p = sum(1 for x in pm if x is not None and x >= 3.0) >= 4
        out.append("- swap ratio per run %s -> %s" % (" ".join(f2(x) for x in sw), "swap effect" if t36s else "no swap effect"))
        out.append("- longest publish-window query / CLEAN-STEADY p99, median over the big merges, per run %s -> %s" % (" ".join(f2(x) for x in pm), "publish spike" if t36p else "no publish spike"))
        for r in keep:
            out.append("  - rep %s per big merge: %s" % (r["rep"], " ".join(f2(x) for x in r["pub_mult"]) or "none"))
    out.append("- T36 verdict: **%s**" % ("no verdict" if t36s is None else ("swap effect" if t36s else "no swap effect") + ", " + ("publish spike" if t36p else "no publish spike")))
    out.append("- a swap effect never explains the T18 failure (T18's window ends at the swap)")
    res["T36"] = (t36s, t36p)
    # T37
    out.append("### T37 scope and repeats")
    out.append("- verdicts are for sift128 on this machine, one insert rate, one seed")
    out.append("- dbpedia768 repeat of `m0` and `d400` (5 runs each): %s" % ("YES, T33 is merge-specific" if t33 == "merge-specific" else "no (T33 is not merge-specific; the dbpedia768 rows with F_merge of 1.0 or more are the keep-up regime, H-K)" if t33 == "not merge-specific" else "decided by the T33 outcome above (%s)" % t33))
    out.append("- a ratio of 1.3 or more that decides a reading and comes from fewer than 5 valid runs is not quoted: every verdict above is a no verdict then")
    # the reading in advance
    applies = []
    if res["T31"]:
        applies.append(1)
    if res["T32"] and t33 == "not merge-specific":
        applies.append(2)
    if t33 == "merge-specific" and t34.startswith("dose"):
        applies.append(3)
    if t36s or t36p:
        applies.append(4)
    if t33 == "merge-specific" and t34.startswith("no dose") and t35 is False:
        applies.append(5)
    if t35:
        applies.append(6)
    outcome = applies[0] if len(applies) == 1 else 7
    return out, outcome, applies, res


def quiet_bound(runs):
    """T30 as amended (Amendment 1): each run's quiet_pre p99 within 1.25x of the median of its own arm's runs"""
    by = {}
    for r in runs:
        if "q99" in r:
            by.setdefault(r["arm"], []).append(r["q99"])
    for r in runs:
        m = med(by.get(r["arm"], []))
        if m and "q99" in r and (r["q99"] > 1.25 * m or r["q99"] < m / 1.25):
            r["void"].append("quiet_pre p99 %.1f us is outside 1.25x of the median %.1f us of arm %s" % (r["q99"], m, r["arm"]))


def attempt1_line():
    """one line on attempt 1 (tag fix10md): counted with this script's checks, no verdict is computed from it"""
    try:
        rows, _sup = load_rows(RESULTS1, TAG1)
        if not rows:
            return None
        rs = [analyse(rows[k], False) for k in rows if k[0] in ARMS]
        bad = [r for r in rs if r["void"]]
        cp = sorted(set(str(r["row"].get("cpus")) for r in rs))
        return "Attempt 1 (tag %s, %s): %d of %d runs VOID by the T30 checks (cpus seen %s, cpus expected 4; before the quiet_pre bound); no verdict was computed from it and none of its rows is used below." % (TAG1, os.path.relpath(RESULTS1, B), len(bad), len(rs), ", ".join(cp))
    except Exception as ex:  # a missing trace of attempt 1 must not stop the scoring of attempt 2
        return "Attempt 1 (tag %s) could not be counted: %s" % (TAG1, ex)


def report(rows, sup, smoke, tag):
    reading("run order: the wrapper runs REP-MAJOR (rep 1 to 5 outer, the 8 arms in a fixed order inner) so that machine drift (heat, clocks, governor) is spread over all arms and cannot sit on one; the registered text does not fix the order and this scorer does not depend on it (runs are keyed by arm and rep)")
    reading("the harness copy of TieredIndex swaps differently from tiervec main (main: publish() with held views and settleFloor(); harness: a bare view assignment and cleanupFloor); doMerge and build are the same, so T36 (the swap) may not transfer to tiervec main while T33 to T35 should (tiervec 4808544)")
    runs = [analyse(rows[k], smoke) for k in sorted(rows, key=lambda k: (ORDER.index(k[0]) if k[0] in ORDER else 99, k[1])) if k[0] in ARMS]
    unknown = [k for k in rows if k[0] not in ARMS]
    a1 = None if smoke else attempt1_line()
    L = ["# Tier merge latency diagnostic: scoring of T30 to T37", "", a1 or "", "Tag `%s`; %d rows read, %d later rows replaced an earlier row of the same arm and rep; unknown arms: %s." % (tag, len(rows), sup, unknown or "none"), ""]
    quiet_bound(runs)
    reading("T30 quiet_pre bound, as amended by Amendment 1 (written after attempt 1): a run is VOID when its quiet_pre p99 is more than 1.25 times above or below the median quiet_pre p99 of the runs of its OWN arm (the registered first text used the median of all runs, which voids st2 for its two-segment layout)")
    L += ["## Runs (T30: VOID runs are shown and left out of every verdict)", "",
          "| arm | rep | status | quiet p99 us | loop p99 us | F_pace | n in-merge | n clean | F_total | F_clean | F_merge | swap | pub x | merges | busy | bp waits | GC in merge ms | freq pre / in / clean MHz (mean, p10) |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in runs:
        if "p99_loop" not in r:
            L.append("| %s | %s | VOID: %s | | | | | | | | | | | | | | | |" % (r["arm"], r["rep"], "; ".join(r["void"])))
            continue
        fr = r.get("freq")
        fx = "na" if not fr else " / ".join(("%.0f, %.0f" % (v[0] / 1000, v[1] / 1000)) if v else "na" for v in (fr["pre"], fr["in"], fr["clean"]))
        stt = "VOID" if r["void"] else "NOKEEPUP" if r["nokeepup"] else "ok"
        L.append("| %s | %s | %s | %.1f | %.0f | %s | %d | %d | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            r["arm"], r["rep"], stt, r["q99"], r["p99_loop"], f2(r["F_pace"]), r["n_in"], r["n_cl"], f2(r["F_total"]), f2(r["F_clean"]), f2(r["F_merge"]), f2(r["swap"]), f2(r["pub_med"]),
            r["n_merges"], f2(r["busy"]), r["bp"], f0(r["gc_in_ms"]), fx))
    L.append("")
    bad = [r for r in runs if r["void"]]
    for r in bad:
        L.append("- VOID %s rep %s: %s" % (r["arm"], r["rep"], "; ".join(r["void"])))
    L += ["", "## Per merge and per bucket (valid runs)", "", "| arm | rep | merge mean s | merge max s | merge share of loop | p99 turns 0-99 | 100-199 | 200-299 | p50 turns 0-99 |", "|---|---|---|---|---|---|---|---|---|"]
    for r in runs:
        if r["void"] or "p99_loop" not in r:
            continue
        L.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (r["arm"], r["rep"], f2(r["merge_s"] / r["n_merges"] if r["n_merges"] else None), f2(r["merge_max_s"]), f2(r["merge_share"]), f0(r["b0_p99"]), f0(r["b1_p99"]), f0(r["b2_p99"]), f0(r["b0_p50"])))
    d400 = med([r["cpu_s"] for r in valid(runs, "d400")])
    m0 = valid(runs, "m0")
    if d400 and m0:
        L += ["", "Merge CPU proxy (T-figures, PROXY only: includes seals and the insert path; the exact figure needs P7): (median `m0` loop_cpu_s minus median `d400` loop_cpu_s) / median merges = %.2f cpu-s per merge" % ((med([r["cpu_s"] for r in m0]) - d400) / max(1, med([r["loop_merges"] for r in m0])))]
    L += ["", "## Verdicts", ""]
    v, outcome, applies, _res = verdicts(runs)
    L += v
    incomplete = [x for x in ORDER if len(valid(runs, x)) < 5]
    L += ["", "## The reading in advance", "", "Outcome number: **%d**%s (readings 1 to 6 that apply: %s; 7 = several hold or none)" % (outcome, "" if len(applies) == 1 else " (several or none)", applies or "none"),
          ("INCOMPLETE: arms with fewer than 5 valid runs: %s; the number is not a reading until they have 5 (T30)" % ", ".join(incomplete)) if incomplete else "all 8 arms have 5 valid runs",
          "The meaning of each outcome is the list in the registered section; this script only names the number."]
    if smoke:
        L += ["", "SMOKE MODE: sizes are not the registered ones; nothing here is a result."]
    L += ["", "## Readings where the registered text is open", ""] + ["- " + s for s in READINGS]
    return "\n".join(L)


# ------------------------------------------------------------------------------------------------ crosscheck against the draft and the digest
def rtab_row(a, r):
    q99, q50 = r["q99"], r["q50"]
    cl = r["p99_cl"]
    return ("| %s | %.1f | %d | %.0f | %.2f | %d | " % (a, q99, r["n_in"], r["p99_in"], r["p99_in"] / q99, r["n_cl"]) +
            (("%.0f | %.2f | %.2f" % (cl, cl / q99, r["p99_in"] / cl)) if cl else "na | na | na") +
            " | %.2f | " % (r["p50_in"] / q50) + (("%.2f" % (r["p50_cl"] / q50)) if cl else "na") + " | %d | " % r["n_post"] +
            (("%.2f" % (r["p99_post"] / cl)) if (cl and r["p99_post"]) else "na") + " | %s, %s | %.2f |" % (r["gc_n"], r["gc_ms"], r["busy"]))


def crosscheck():
    rows = [json.loads(line) for line in open(LAYOUT_RESULTS) if line.strip()]
    draft = [x.strip() for x in open(DRAFT, encoding="utf-8") if re.match(r"^\| x[0-9.]+-t\d+-L \|", x)]
    dig = [x for x in open(DIGEST, encoding="utf-8").read().splitlines() if re.match(r"^\| x[0-9.]+-t\d+-L \| yes \|", x)]
    assert len(draft) == 16 and len(dig) == 16, (len(draft), len(dig))
    ok_rows = ok_ratio = 0
    idx = 0
    ratios = {}
    for ds in ("sift128", "dbpedia768"):
        for x in rows:
            if x.get("dataset") != ds or not str(x.get("arm", "")).endswith("-L"):
                continue
            Q = sorted((int(p[5]), int(p[6]), int(p[3])) for p in (line.split(",") for line in open("%s/%s-%s.trace.csv" % (LAYOUT_DIR, ds, x["arm"])) if line.startswith("Q,loop")))
            tags, _pub = windows(Q, tasks_of(x), x["n"])
            g = lambda t: [Q[i][1] for i, tg in enumerate(tags) if tg == t]
            inm, clean, post = g("in"), g("clean"), g("post")
            r = {"q99": x["quiet_pre_p99_us"], "q50": x["quiet_pre_p50_us"], "n_in": len(inm), "p99_in": us(pct(inm, 0.99)), "p50_in": us(pct(inm, 0.5)), "n_cl": len(clean),
                 "p99_cl": us(pct(clean, 0.99)) if len(clean) >= 100 else None, "p50_cl": us(pct(clean, 0.5)) if len(clean) >= 100 else None, "n_post": len(post),
                 "p99_post": us(pct(post, 0.99)) if len(post) >= 100 else None, "gc_n": x["gc_count_loop"], "gc_ms": x["gc_ms_loop"], "busy": x["loop_cores_busy"]}
            mine = rtab_row(x["arm"], r)
            ok_rows += mine == draft[idx]
            if mine != draft[idx]:
                print("MISMATCH\n  mine  %s\n  draft %s" % (mine, draft[idx]))
            ratios[(ds, x["arm"])] = r["p99_in"] / r["q99"]
            idx += 1
    for i, line in enumerate(dig):  # the digest lists the rows by arm name: sift128 first, then dbpedia768
        c = [a.strip() for a in line.strip("|").split("|")]
        ok_ratio += abs(ratios[("sift128" if i < 8 else "dbpedia768", c[0])] - float(c[7])) < 0.006
    print("crosscheck: %d of 16 table rows equal the draft's rows string for string; %d of 16 T18 ratios equal the digest to 2 decimals" % (ok_rows, ok_ratio))
    return ok_rows == 16 and ok_ratio == 16


# ------------------------------------------------------------------------------------------------ wrapper check
def check_wrapper():
    src = open(WRAPPER, encoding="utf-8").read()
    for name, want in (("TDC", TDC), ("LB", LB)):
        m = re.search(r'^%s="(.*)"$' % name, src, re.M)
        assert m and m.group(1) == want, (name, m and m.group(1))
    m = re.search(r'^MX="(.*)"$', src, re.M)
    assert m and m.group(1).replace("$LB", LB) == MX, m and m.group(1)
    blk = src.split("# ARM-TABLE-BEGIN\n")[1].split("# ARM-TABLE-END")[0].strip().splitlines()
    got = {}
    for line in blk:
        m = re.match(r'^diagarm (\S+)\s+"(.*?)"\s+(\d+) (\d+)\s*(.*)$', line.strip())
        assert m, line
        ctor = m.group(2).replace("$MX", MX).replace("$TDC", TDC).replace("$SEAL", str(NPOS * 9 // 10))
        got[m.group(1)] = (ctor, int(m.group(3)), int(m.group(4)), m.group(5).strip())
    want = {a: (s[0], s[1], s[2], s[3]) for a, s in ARMS.items()}
    assert got == want, "\n%s\n%s" % (got, want)
    assert list(got) == ORDER, list(got)
    print("check-wrapper: the %d arms of run_diag.sh equal the table of this script (ctor, turns, rate, extra args, order)" % len(got))
    return True


# ------------------------------------------------------------------------------------------------ selftest
def selftest():
    fails = []

    def check(name, cond, info=""):
        print(("PASS " if cond else "FAIL ") + name + ((" " + str(info)) if (info and not cond) else ""))
        if not cond:
            fails.append(name)
    ms = 1_000_000
    qr = [{"arm": "st2", "q99": v, "void": []} for v in (336.0, 342.0, 350.0, 375.0, 340.0)] + [{"arm": "m0", "q99": v, "void": []} for v in (226.0, 230.0, 232.0, 300.0, 228.0)]
    quiet_bound(qr)
    check("S0 per-arm quiet_pre bound (Amendment 1): st2 at 336 to 375 is valid, an m0 run at 300 against an arm median of 230 is VOID", [bool(r["void"]) for r in qr] == [False] * 5 + [False, False, False, True, False], [r["void"] for r in qr])
    check("S1 percentile definition", pct([1, 2, 3, 4], 0.5) == 2 and pct(list(range(1, 101)), 0.99) == 99 and pct([5], 0.99) == 5)
    # synthetic loop: queries every 1 ms from t = 10 s to 16 s, 100 us each, 1000 us inside a merge. tasks: seal 11.0-11.1 s (kind 1), merge 12.0-12.5 s (kind 2, big), merge 14.0-14.2 s (kind 2, small)
    base = 10_000_000_000
    T = [(1, base + 1000 * ms, base + 1100 * ms, 100), (2, base + 2000 * ms, base + 2500 * ms, 80000), (2, base + 4000 * ms, base + 4200 * ms, 5000)]
    Q = []
    for k in range(6000):
        t0 = base + k * ms
        inside = any(s <= t0 < e for kk, s, e, _r in T if kk == 2)
        Q.append((t0, 1000 * 1000 if inside else 100 * 1000, k // 4))
    tags, pub = windows(Q, T, 100000)
    # brute force with plain interval arithmetic (a different code path)
    def brute(t0, d):
        t1 = t0 + d
        def ov(kinds):
            return any(s - TOL < t1 and e + TOL > t0 for k, s, e, _r in T if k in kinds)
        if ov((2,)):
            return "in"
        if ov((1, 2)):
            return "task"
        ends_before = [e for _k, _s, e, _r in T if e <= t0]
        mer = [e for k, _s, e, _r in T if k == 2 and e <= t0 - TOL]
        if not ends_before or t0 - max(ends_before) >= 10**9:
            return "clean"
        if mer and t0 - max(mer) <= 500 * ms:
            return "post"
        return "other"
    bad = [i for i, (t0, d, _t) in enumerate(Q) if tags[i] != brute(t0, d)]
    check("S2 windows equal a brute-force classification on 6000 synthetic queries", not bad, bad[:5])
    c = {t: tags.count(t) for t in set(tags)}
    check("S3 window counts are plausible (in-merge about 700 = 500 + 200 ms of queries, post about 2 x 500, clean present)", 690 < c.get("in", 0) < 720 and 900 < c.get("post", 0) < 1100 and c.get("clean", 0) > 1000, c)
    check("S4 one PUBLISH WINDOW value per BIG merge (1 big merge)", len(pub) == 1 and pub[0] == 1000 * 1000, pub)
    # the T33 logic and status words
    check("S5 status words", status([3, 3, 3, 3, 1], 2.0) == "above" and status([1, 1, 1, 1, 3], 2.0) == "below" and status([3, 3, 1, 1, 1], 2.0) == "split" and status([3, 3, 3, 3, 3], 2.0) == "above")
    check("S5b split case", status([3, 3, 3, 1, 1], 2.0) == "split" and status([3, 3, 1, 1], 2.0) == "split")
    # rule logic on synthetic runs: all arms 5 valid runs, answers set by construction
    def mk(arm, rep, **kw):
        r = {"arm": arm, "rep": rep, "void": [], "nokeepup": False, "F_pace": 1.0, "F_merge": None, "F_total": None, "swap": None, "pub_med": None, "p99_cl": 1000.0, "p99_loop": 500.0, "p50_cl": 200.0, "p50_loop": 200.0,
             "slow_in": 0, "slow_in_pause": 0, "in_pause": 0, "in_nopause": 0, "slow_in_nopause": 0, "gc_in_ms": 0, "gc_oth_ms": 0, "gc_share": 0, "gc_max_ms": 0, "pub_mult": []}
        for k in ("b0", "b1", "b2"):
            r[k + "_p99"] = 500.0
        r.update(kw)
        return r
    runs = []
    for rep in range(1, 6):
        runs += [mk("m0", rep, F_merge=0.6, F_total=4.0, swap=0.9, pub_med=1.5), mk("m0bt2", rep, F_merge=0.6), mk("m0bt6", rep, F_merge=0.6),
                 mk("d400", rep, F_pace=3.0), mk("d4000", rep, F_pace=3.0), mk("d0", rep, F_pace=1.1), mk("st1", rep), mk("st2", rep)]
    _o, outc, ap, res = verdicts(runs)
    check("S6 expected outcome: T31 holds (d400 above, d0 below), T33 not merge-specific -> outcome 1", outc == 1 and res["T33"] == "not merge-specific" and res["T31"] is True, (outc, ap, res))
    runs = []
    for rep in range(1, 6):
        runs += [mk("m0", rep, F_merge=2.0, F_total=4.0, swap=0.9, pub_med=1.5), mk("m0bt2", rep, F_merge=1.0), mk("m0bt6", rep, F_merge=2.6),
                 mk("d400", rep, F_pace=1.2), mk("d4000", rep, F_pace=1.2), mk("d0", rep, F_pace=1.1), mk("st1", rep), mk("st2", rep)]
    _o, outc, ap, res = verdicts(runs)
    check("S7 merge-specific with a dose (bt2 1.0 <= bt3 2.0 <= bt6 2.6) -> outcome 3", outc == 3 and res["T33"] == "merge-specific" and res["T34"].startswith("dose"), (outc, ap, res))
    runs = [r for r in runs if not (r["arm"] == "m0" and r["rep"] == 5)]
    _o, outc, ap, res = verdicts(runs)
    check("S8 an arm with fewer than 5 valid runs has no verdict", res["T33"].startswith("no verdict") and outc == 7, (outc, res["T33"]))
    # GC log, calibration and frequency log
    with tempfile.TemporaryDirectory() as d:
        gl = os.path.join(d, "gc.log")
        off = 5_000_000_000_000  # nanoTime minus uptime
        lines = ["[%dns][info][gc] GC(0) Pause Young (Normal) (G1 Evacuation Pause) 12M->4M(64M) 3.000ms" % (2_000 * ms + 3 * ms),
                 "[%dns][info][gc] GC(1) Pause Full (System.gc()) 4M->2M(64M) 8.000ms" % (3_000 * ms + 8 * ms),
                 "[%dns][info][gc] GC(2) Pause Full (System.gc()) 4M->2M(64M) 8.000ms" % (3_500 * ms + 8 * ms)]
        open(gl, "w").write("\n".join(lines) + "\n")
        raw = P.parse_gclog(gl)
        marks = [(off + 3_000 * ms - 1 * ms, off + 3_008 * ms + 1 * ms), (off + 3_500 * ms - 1 * ms, off + 3_508 * ms + 1 * ms)]
        cal = P.calibrate(marks, raw)
        check("S9 GC log: 3 pauses parsed, clock calibration window not negative and the offset within 3 ms", len(raw) == 3 and cal is not None and cal[1] >= 0 and abs(cal[0] - off) < 3 * ms, (len(raw), cal))
        fq = os.path.join(d, "x.freq.csv")
        open(fq, "w").write("# header\n1000,400000,400000,400000,400000\n2000,4000000,4000000,4000000,4000000\nbad,line\n")
        fs = read_freq(fq)
        check("S10 frequency log: two samples, header and a bad line skipped", len(fs) == 2 and fs[1][1][0] == 4000000)
        st = freq_stats([1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
        check("S11 frequency stats mean and p10", st == (5.5, 1), st)
    # the wrapper's arm table
    try:
        check_wrapper()
        check("S12 wrapper arm table equals this script's table", True)
    except AssertionError as ex:
        check("S12 wrapper arm table equals this script's table", False, ex)
    print("selftest: %d failed" % len(fails))
    return not fails


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=RESULTS)
    ap.add_argument("--tag", default=TAG)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--crosscheck", action="store_true")
    ap.add_argument("--check-wrapper", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return 0 if selftest() else 1
    if a.crosscheck:
        return 0 if crosscheck() else 1
    if a.check_wrapper:
        return 0 if check_wrapper() else 1
    rows, sup = load_rows(a.results, a.tag)
    if not rows:
        print("no rows with tag %s in %s" % (a.tag, a.results), file=sys.stderr)
        return 2
    print(report(rows, sup, a.smoke, a.tag))
    return 0


if __name__ == "__main__":
    sys.exit(main())

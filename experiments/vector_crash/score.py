#!/usr/bin/env python3
# Part of the vector crash and concurrency study of humemai/mmdbbench#107 (experiments/vector_crash/README.md). Rules 2 and 3 are the matched-control rules of amendment A5.
# score.py a OUTDIR   : study A verdict per (jdk, kill point) from OUTDIR/results-jdk<v>.txt (the rules of README.md section 3, in code)
# score.py b OUTDIR   : study B correctness verdict per cell and descriptive latency table from OUTDIR/jdk<v>/*.txt
# Every figure printed here is generated from the result files; none is typed into any report by hand.
import glob
import math
import os
import re
import statistics as st
import sys
from collections import Counter

KV = re.compile(r"(\w+)=(\S+)")
A_ZERO = [
    "lost",
    "bad_vec",
    "phantom_rb",
    "deleted_present",
    "unknown_rows",
    "partial_txn",
    "dup_rows",
    "bad_vec_type",
    "idindex_bad",
    "exact_miss",
    "exact_sql_mismatch",
    "ghost",
    "deleted_returned",
    "graph_miss_recent",
    "verify_exception",
    "ledger_parse_error",
]
A_NULLS = ["null_rows", "child_null_rows"]  # any of them in ANY run of a kill point, valid or not, is a FAIL
# Probe of a final miss (ConcStudy.probeFinalMisses): explains `final_miss`, never decides it. Classes: absent (no row with that id), ranked_low (in the table, found by a larger k or efSearch),
# not_found (in the table, found by neither), exact_not_1 (its stored vector is not its own nearest, counted besides the other three), probe_errors (the probe itself threw).
B_PROBE = [
    "final_miss_absent",
    "final_miss_ranked_low",
    "final_miss_not_found",
    "final_miss_exact_not_1",
    "final_probe_errors",
]
B_ZERO = [
    "ryw_same_miss",
    "ryw_other_miss",
    "ryw_tx_miss",
    "dirty_read",
    "del_found",
    "exceptions",
    "workers_failed",
    "count_mismatch",
    "hang",
    "cross_index_leak",
    "null_rows",
]
# Amendment A8 (2026-12-18): the gate of the final check is final_exact_miss (a sampled row is not found by id, or its stored vector is not its own exact nearest). final_miss, the approximate
# self-miss at k 10 and efSearch 100, is descriptive. A result without final_exact_miss (a run before A8) is judged by the old rule: final_miss must be 0.
B_FINAL_GATE = "final_exact_miss"
B_FINAL_OLD = "final_miss"
KILL_POINTS = ["control", "insert", "aftercommit", "rebuild", "swap", "graphwrite", "reopen"]
ROW_BAND = 0.15  # A5: a killed run is compared with the controls whose row count is within 15 percent of its own
MIN_CONTROLS = 3  # fewer: the run is not comparable
RECALL_MARGIN = 0.02


def env_list(name, default):
    return os.environ.get(name, default).split()


def expected_cells():
    """Every (jdk, cell group) with its repetitions that the registration asks for: a unit that is not there is INCOMPLETE, never silently passed."""
    reps = int(os.environ.get("B_REPS", "3"))
    want = {}
    for jdk in env_list("JDKS", "25 21"):
        for n in env_list("B_SIZES", "500 999 1000 1500 5000 20000 100000"):
            want[(jdk, f"h-n{n}")] = reps
        for n in env_list("LIGHT_SIZES", "500 1000 20000"):
            want[(jdk, f"l-n{n}")] = reps
        for m in env_list("MANY_M", "1 4 16 64"):
            for p in ["1"] if m == "1" else ["1", "4"]:
                want[(jdk, f"m-M{m}-p{p}")] = reps
    return want


def finish(study, verdicts):
    """FAIL when any unit has a violation; else INCOMPLETE when any unit is short; else PASS. Exit 0 judged (PASS or FAIL), 3 INCOMPLETE."""
    v = "FAIL" if "FAIL" in verdicts else ("INCOMPLETE" if "INCOMPLETE" in verdicts or not verdicts else "PASS")
    print(
        f"STUDY {study} VERDICT: {v} (units: {len(verdicts)}, fail {verdicts.count('FAIL')}, incomplete {verdicts.count('INCOMPLETE')})"
    )
    return 3 if v == "INCOMPLETE" else 0


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("nan")


def pctl(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, max(0, int(-(-p / 100 * len(v) // 1)) - 1))] if v else float("nan")


def compare(run, controls):
    """A5. None when the run is not comparable; else (graph misses above the matched maximum, recall below the matched minimum minus the margin, matched controls)."""
    rows = num(run.get("rows"))
    near = [c for c in controls if abs(num(c["rows"]) - rows) <= ROW_BAND * rows]
    if len(near) < MIN_CONTROLS:
        return None
    miss_over = not num(run.get("graph_miss")) <= max(num(c["graph_miss"]) for c in near)
    recall_under = not num(run.get("recall_mean")) >= min(num(c["recall_mean"]) for c in near) - RECALL_MARGIN - 1e-9
    return miss_over, recall_under, len(near)


def study_a(out):
    rows = {}
    for f in sorted(glob.glob(os.path.join(out, "results-jdk*.txt"))):
        jdk = re.search(r"jdk(\d+)", os.path.basename(f)).group(1)
        for line in open(f):
            if line.startswith("RUN "):
                d = dict(KV.findall(line))
                d["_line"] = line
                rows.setdefault((jdk, d["kp"]), []).append(d)
    need_kill = int(os.environ.get("A_ITERS", "20"))
    need_ctrl = int(os.environ.get("A_CONTROL_ITERS", "40"))
    verdicts = []
    for jdk in sorted(set(env_list("JDKS", "25 21")) | {k[0] for k in rows}):
        ctrl = [
            r
            for r in rows.get((jdk, "control"), [])
            if r.get("valid") == "1"
            and all(math.isfinite(num(r.get(k))) for k in ("rows", "graph_miss", "recall_mean"))
        ]
        span = (
            f"rows {min(num(r['rows']) for r in ctrl):.0f} to {max(num(r['rows']) for r in ctrl):.0f}"
            if ctrl
            else "no rows"
        )
        print(f"== jdk {jdk}: usable control runs {len(ctrl)}, {span}")
        for kp in env_list("A_KPS", " ".join(KILL_POINTS)):
            rs = rows.get((jdk, kp))
            if rs is None:
                print(f"{kp:12s} no run INCOMPLETE")
                verdicts.append("INCOMPLETE")
                continue
            need = need_ctrl if kp == "control" else need_kill
            valid = [r for r in rs if r.get("valid") == "1"]
            bad = {k: int(sum(num(r.get(k, "0")) for r in valid)) for k in A_ZERO}
            bad.update({k: int(sum(num(r.get(k, "0")) for r in rs)) for k in A_NULLS})
            bad = {k: v for k, v in bad.items() if v}
            cov = ""
            cov_ok = True
            if kp == "rebuild":
                f = sum(1 for r in valid if r.get("rb_alive_at_kill") == "1") / max(1, len(valid))
                cov, cov_ok = f"rb_alive_at_kill {f:.2f}", f >= 0.5
            elif kp == "swap":
                dc = num(valid[0].get("d_cal_ms")) if valid else float("nan")
                z = sum(
                    1
                    for r in valid
                    if (r.get("rb_alive_at_kill") == "1" and num(r.get("ms_since_rb_on")) >= 0.85 * dc)
                    or (r.get("rb_alive_at_kill") == "0" and 0 <= num(r.get("ms_since_rb_off")) <= 300)
                ) / max(1, len(valid))
                cov, cov_ok = f"swap_zone {z:.2f}", z >= 0.5
            elif kp == "graphwrite":
                f = sum(1 for r in valid if num(r.get("ms_since_gf", "-1")) >= 0) / max(1, len(valid))
                cov, cov_ok = f"gf_seen {f:.2f}", f >= 0.5
            elif kp == "reopen":
                cov = "last_marker " + str(dict(Counter(r.get("last_marker") for r in valid)))
            misses, recalls, not_cmp = [], [], 0
            if kp != "control":
                for r in valid:
                    c = compare(r, ctrl)
                    if c is None:
                        not_cmp += 1
                        continue
                    if c[0]:
                        misses.append(r)
                    if c[1]:
                        recalls.append(r)
            short = len(valid) < need or not cov_ok or 2 * not_cmp > len(valid)
            if bad:
                verdict = "FAIL"
            elif short:
                verdict = "INCOMPLETE"
            else:
                verdict = "FAIL" if misses or recalls else "PASS"
            verdicts.append(verdict)
            rec = [num(r.get("recall_mean")) for r in valid]
            extra = (
                ""
                if kp == "control"
                else (
                    f" comparable {len(valid) - not_cmp} not_comparable {not_cmp} graph_miss_over_matched {len(misses)} recall_under_matched {len(recalls)}"
                )
            )
            print(
                f"{kp:12s} valid {len(valid):3d}/{len(rs):3d} (need {need}) {verdict:10s} violations {bad or 0}{extra} recall_min {min(rec) if rec else float('nan'):.4f} {cov}"
            )
            if valid:
                fq = [num(r.get("first_q_ms")) for r in valid]
                op = [num(r.get("open_ms")) for r in valid]
                se = [num(r.get("settle_ms")) for r in valid]
                print(
                    f"{'':12s} open_ms median {st.median(op):.0f} p95 {pctl(op, 95):.0f}  first_q_ms median {st.median(fq):.0f} p95 {pctl(fq, 95):.0f} max {max(fq):.0f}  settle_ms median {st.median(se):.0f} max {max(se):.0f}"
                )
            for r in rs:
                if any(num(r.get(k, "0")) for k in A_NULLS) or (
                    r.get("valid") == "1" and any(num(r.get(k, "0")) for k in A_ZERO)
                ):
                    print("   VIOLATING RUN:", r["_line"].strip()[:400])
            for r in {id(x): x for x in misses + recalls}.values():
                print(
                    f"   OUTSIDE THE MATCHED CONTROLS: attempt {r.get('attempt')} rows {r.get('rows')} graph_miss {r.get('graph_miss')} recall_mean {r.get('recall_mean')}"
                )
    return finish("A", verdicts)


def study_b(out):
    cells, probes, controls = {}, {}, {}
    for f in sorted(glob.glob(os.path.join(out, "jdk*", "*.txt"))):
        jdk = re.search(r"jdk(\d+)", os.path.basename(os.path.dirname(f))).group(1)
        label = os.path.basename(f)[:-4]
        grp = re.sub(r"-r\d+$", "", label)
        res, lat, probe = {}, [], []
        for line in open(f, errors="replace"):
            if line.startswith("RES "):
                res = dict(KV.findall(line))
            elif line.startswith("FINAL_MISS "):
                probe.append(dict(KV.findall(line)))
            elif line.startswith("LAT "):
                lat.append(dict(KV.findall(line)))
        cells.setdefault((jdk, grp), []).append((label, res, lat, f))
        probes[(jdk, label)] = probe
    for f in sorted(glob.glob(os.path.join(out, "jdk*", "control-n*.control"))):
        jdk = re.search(r"jdk(\d+)", os.path.basename(os.path.dirname(f))).group(1)
        for line in open(f, errors="replace"):
            if line.startswith("CONTROL_RECALL "):
                c = dict(KV.findall(line))
                controls[(jdk, c.get("n0"))] = c
    verdicts = []
    for (jdk, n0), c in sorted(controls.items()):
        if num(c.get("null_rows", "0")):
            print(
                f"== jdk {jdk} control-n{n0}: FAIL violations {{'null_rows': {int(num(c['null_rows']))}}} (A3: any null_rows is a FAIL)"
            )
            verdicts.append("FAIL")
    for key, n in sorted(expected_cells().items()):
        got = sum(1 for r in cells.get(key, []) if r[1])
        if got < n:
            print(f"== jdk {key[0]} {key[1]}: {got} of {n} repetitions have a result: INCOMPLETE")
            verdicts.append("INCOMPLETE")
    for (jdk, grp), reps in sorted(cells.items()):
        bad, incomplete = {}, False
        for label, res, lat, f in reps:
            if not res:
                incomplete = True
                continue
            for k in B_ZERO + [B_FINAL_GATE if B_FINAL_GATE in res else B_FINAL_OLD]:
                v = num(res.get(k, "0"))
                if v:
                    bad[k] = bad.get(k, 0) + int(v)
            if (
                grp.startswith(("h-", "l-"))
                and num(res.get("async_rebuilds", "0"))
                + num(res.get("rebuilds_not_seen_as_async", res.get("inline_rebuilds", "0")))
                == 0
            ):
                incomplete = True
        verdict = "FAIL" if bad else ("INCOMPLETE" if incomplete else "PASS")
        verdicts.append(verdict)
        print(f"== jdk {jdk} {grp}: reps {len(reps)} {verdict} violations {bad or 0}")
        for label, res, lat, f in reps:
            if res and B_FINAL_GATE not in res:
                print(
                    f"   {label}: no {B_FINAL_GATE} in this result (a run before amendment A8): judged by the old rule, final_miss must be 0"
                )
            elif res:
                ctl = controls.get((jdk, res.get("n0")))
                cs = (
                    f"control (no writer) miss {ctl.get('miss')} of {ctl.get('checked')}"
                    if ctl
                    else "control: none in this output"
                )
                print(
                    f"   self-recall {label}: final_miss {res.get('final_miss', 'n/a')} of {res.get('final_checked', 'n/a')} (k 10, efSearch 100, descriptive); {cs};"
                    f" gate final_exact_miss {res.get(B_FINAL_GATE)} of {res.get('final_exact_checked', 'n/a')}"
                )
        for label, res, lat, f in reps:
            # the probe of the final misses (explains final_miss, not part of the verdict); forced=1 lines are the probe's own test hook and are not reported
            real = [p for p in probes.get((jdk, label), []) if p.get("forced") != "1"]
            if res and (num(res.get("final_miss", "0")) or real):
                counts = " ".join(f"{k}={res.get(k, 'n/a')}" for k in B_PROBE)
                print(
                    f"   probe {label}: final_miss {res.get('final_miss', 'n/a')} of {res.get('final_checked', 'n/a')} {counts}"
                    f" rebuild_running_at_end {res.get('final_rebuild_running', 'n/a')} rebuild_count_end {res.get('final_rebuild_count', 'n/a')} rebuild_count_delta {res.get('rebuild_count_delta', 'n/a')}"
                )
                for p in real:
                    print(
                        f"   FINAL_MISS id={p.get('id')} in_table={p.get('in_table')} rank_k100={p.get('rank_k100')} rank_ef={p.get('rank_ef')} (efSearch {p.get('ef')}) exact_rank={p.get('exact_rank')}"
                    )
        agg = {}
        for label, res, lat, f in reps:
            for d in lat:
                agg.setdefault((d["kind"], d["phase"]), []).append(d)
        for (kind, phase), ds in sorted(agg.items()):
            print(
                f"   {kind:13s} {phase:8s} n {sum(int(d['n']) for d in ds):7d} p50_ms median-of-reps {st.median(num(d['p50_ms']) for d in ds):9.4f} p99_ms median-of-reps {st.median(num(d['p99_ms']) for d in ds):9.4f} max_ms {max(num(d['max_ms']) for d in ds):9.2f}"
            )
        if grp.startswith("m-"):
            tp = [num(res.get("query_ops_per_s")) for label, res, lat, f in reps if "query_ops_per_s" in res]
            rb = [num(res.get("rebuilds_per_s")) for label, res, lat, f in reps if "rebuilds_per_s" in res]
            if tp and rb:
                print(f"   query_ops_per_s median {st.median(tp):.1f} rebuilds_per_s median {st.median(rb):.1f}")
    # FLAG (not fail): many-small-indexes scaling, README.md rule 10
    tput = {}
    for (jdk, grp), reps in cells.items():
        m = re.match(r"m-M(\d+)-p(\d+)", grp)
        if m:
            done = [num(r[1].get("query_ops_per_s")) for r in reps if r[1] and "query_ops_per_s" in r[1]]
            if done:
                tput[(jdk, int(m.group(1)), int(m.group(2)))] = st.median(done)
    for (jdk, m, p), v in sorted(tput.items()):
        base = tput.get((jdk, 1, 1))
        if base and m > 1:
            eff = v / (base * min(m, 6))
            print(
                f"SCALING jdk {jdk} M {m} permits {p}: ops/s {v:.1f}, efficiency vs M=1 x min(M,6 cores) {eff:.2f}"
                + ("  FLAG: below 0.5" if eff < 0.5 else "")
            )
    return finish("B", verdicts)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("a", "b"):
        sys.exit("usage: score.py a|b OUTDIR")
    sys.exit(study_a(sys.argv[2]) if sys.argv[1] == "a" else study_b(sys.argv[2]))

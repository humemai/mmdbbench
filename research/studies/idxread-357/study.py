"""Driver and scorer of the read-side index study. `study.py run <outdir>` runs the rounds, `study.py score <outdir>` writes analysis.txt.

Environment (from config.env, set by run_ab.sh): IDX_VERSION, IDX_PYTHON, IDX_HEAP, IDX_ROWS, IDX_ROUNDS, IDX_SCAN_CALLS, IDX_CELL_TIMEOUT_S.
Cells run one at a time, each in a fresh process, in a shuffled order that is new in every round (seeded by the round). Every round runs
every cell once and the control cell twice, so the control shows the run-to-run drift of the same cell.
"""
import json
import os
import random
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
WHEELS = {"native": "arcadedb", "jvm": "arcadedb-jvm"}
KTYPES = ("int", "str")
# (kind, order): none has one order, the control repeats unique/before
CONFIGS = [("none", "after"), ("notunique", "before"), ("notunique", "after"), ("unique", "before"), ("unique", "after"),
           ("unique_hash", "before"), ("unique_hash", "after"), ("unique", "before")]  # the last one is the control (ctl)
FIGS = ("point_hit", "point_miss", "range100", "order_limit100")
CTL_TOL = 0.05


def env(k):
    return os.environ[k]


def cells_of_round(r):
    cells = []
    for w in WHEELS:
        for kt in KTYPES:
            for i, (kind, order) in enumerate(CONFIGS):
                cells.append({"wheel": w, "ktype": kt, "kind": kind, "order": order, "ctl": i == len(CONFIGS) - 1})
    random.Random(1000 + r).shuffle(cells)
    return cells


def run_cell(out, r, idx, c):
    work = os.path.join(out, "work")
    os.makedirs(work, exist_ok=True)
    spec = dict(c, rows=int(env("IDX_ROWS")), seed=7, work=work, scan_calls=int(env("IDX_SCAN_CALLS")))
    pkg = WHEELS[c["wheel"]]
    cmd = ["uv", "run", "--no-project", "--python", env("IDX_PYTHON"), "--with", "%s==%s" % (pkg, env("IDX_VERSION")),
           "python", "-I", "-B", os.path.join(HERE, "cell.py"), json.dumps(spec)]
    e = dict(os.environ)
    heap = "-Xmx" + env("IDX_HEAP")
    e["ARCADEDB_JVM_ARGS" if c["wheel"] == "jvm" else "ARCADEDB_NATIVE_ISOLATE_ARGS"] = heap
    t0 = time.time()
    try:
        p = subprocess.run(cmd, env=e, capture_output=True, text=True, timeout=int(env("IDX_CELL_TIMEOUT_S")), cwd="/")
        so, se, rc = p.stdout, p.stderr, p.returncode
    except subprocess.TimeoutExpired as ex:
        so, se, rc = (ex.stdout or b"").decode(errors="replace") if isinstance(ex.stdout, bytes) else (ex.stdout or ""), "timeout", 124
    res = None
    for line in so.splitlines():
        if line.startswith("RESULT_JSON "):
            res = json.loads(line[len("RESULT_JSON "):])
    if res is None:
        res = {"ok": False, "error": "no RESULT_JSON (rc %s): %s" % (rc, se[-400:])}
    res.update({"round": r, "idx": idx, "ctl": c["ctl"], "rc": rc, "wall_s": time.time() - t0, "spec": {k: v for k, v in spec.items() if k != "work"}})
    with open(os.path.join(out, "cells.jsonl"), "a") as f:
        f.write(json.dumps(res) + "\n")
    return res


def run(out):
    os.makedirs(out, exist_ok=True)
    rounds = int(env("IDX_ROUNDS"))
    deadline = float(os.environ.get("IDX_DEADLINE", "0"))
    bad = 0
    for r in range(rounds):
        for i, c in enumerate(cells_of_round(r)):
            if deadline and time.time() > deadline:
                print("deadline reached before round %d cell %d" % (r, i), flush=True)
                return 7
            res = run_cell(out, r, i, c)
            tag = "ok" if res["ok"] else "FAILED " + str(res.get("error"))
            print("round %d cell %2d %-6s %-3s %-11s %-6s %s %.0fs" % (r, i, c["wheel"], c["ktype"], c["kind"], c["order"], tag, res["wall_s"]), flush=True)
            bad += 0 if res["ok"] else 1
    return 6 if bad else 0


def boot_ci(xs, seed=1, n=10000):
    rng = random.Random(seed)
    meds = sorted(statistics.median(rng.choices(xs, k=len(xs))) for _ in range(n))
    return meds[int(0.025 * n)], meds[int(0.975 * n) - 1]


def score(out):
    rows = [json.loads(l) for l in open(os.path.join(out, "cells.jsonl"))]
    ok = [x for x in rows if x["ok"]]
    L = ["read-side index study, #357. Cells %d, valid %d, failed %d." % (len(rows), len(ok), len(rows) - len(ok))]
    ids = sorted({x["identity"]["version"] + " " + x["identity"]["backend"] + " engine " + x["identity"]["engine"] for x in ok})
    L.append("wheels: " + "; ".join(ids))
    for x in rows:
        if not x["ok"]:
            L.append("FAILED round %s %s: %s" % (x["round"], x["spec"], x.get("error")))
    by = {}
    for x in ok:
        s = x["spec"]
        by.setdefault((s["wheel"], s["ktype"], s["kind"], s["order"], x["ctl"]), {})[x["round"]] = x
    rounds = sorted({x["round"] for x in ok})
    L.append("rounds: %s; a ratio is the median over rounds of the per-round cell/none ratio of the median call time, with a 95%% bootstrap interval" % rounds)
    L.append("CSV wheel,ktype,kind,order,figure,median_us,rel_range,ratio_vs_none,ratio_lo,ratio_hi,ctl_ratio,verdict,load_s,index_build_s,db_mb,peak_rss_mb")
    for w in WHEELS:
        for kt in KTYPES:
            none = by.get((w, kt, "none", "after", False), {})
            ctl_a = by.get((w, kt, "unique", "before", False), {})
            ctl_b = by.get((w, kt, "unique", "before", True), {})
            for kind, order in CONFIGS[:-1]:
                cell = by.get((w, kt, kind, order, False), {})
                for fig in FIGS:
                    vals = [cell[r]["figs"][fig]["median_us"] for r in cell]
                    if not vals:
                        continue
                    med = statistics.median(vals)
                    rel = (max(vals) - min(vals)) / med if med else 0.0
                    rs = [cell[r]["figs"][fig]["median_us"] / none[r]["figs"][fig]["median_us"] for r in cell if r in none]
                    cr = [ctl_b[r]["figs"][fig]["median_us"] / ctl_a[r]["figs"][fig]["median_us"] for r in ctl_a if r in ctl_b]
                    ctl = statistics.median(cr) if cr else float("nan")
                    lo, hi = boot_ci(rs) if len(rs) >= 3 else (float("nan"), float("nan"))
                    if not cr or abs(ctl - 1) > CTL_TOL:
                        verdict = "INVALID(control)"
                    elif len(rs) < 3 or (hi - lo) > 0.20 * statistics.median(rs):
                        verdict = "WEAK"
                    else:
                        verdict = "FASTER" if hi < 0.95 else ("SLOWER" if lo > 1.05 else "SAME")
                    inf = [cell[r]["info"] for r in cell]
                    L.append("CSV %s,%s,%s,%s,%s,%.1f,%.3f,%.3f,%.3f,%.3f,%.3f,%s,%.2f,%.2f,%.1f,%.0f" % (
                        w, kt, kind, order, fig, med, rel, statistics.median(rs) if rs else float("nan"), lo, hi, ctl, verdict,
                        statistics.median(i["load_s"] for i in inf), statistics.median(i["index_build_s"] for i in inf),
                        statistics.median(i["db_bytes"] for i in inf) / 1048576, statistics.median(i["peak_rss_kb"] for i in inf) / 1024))
    peak = max((x["info"]["peak_rss_kb"] for x in ok), default=0) / 1024
    L.append("highest peak RSS of any cell: %.0f MB" % peak)
    txt = "\n".join(L) + "\n"
    open(os.path.join(out, "analysis.txt"), "w").write(txt)
    verdicts = [l.split(",")[11] for l in L if l.startswith("CSV ") and not l.startswith("CSV wheel")]
    json.dump({"cells": len(rows), "valid": len(ok), "counts": {v: verdicts.count(v) for v in set(verdicts)}, "peak_rss_mb": peak},
              open(os.path.join(out, "verdict.json"), "w"), indent=1)
    return 0 if len(ok) == len(rows) and ok else 6


if __name__ == "__main__":
    cmd, out = sys.argv[1], os.path.abspath(sys.argv[2])
    sys.exit(run(out) if cmd == "run" else score(out))

#!/usr/bin/env python3
"""REMOVE WHEN: the study (README.md here) is reported or dropped. WRITTEN 2026-11-07, NEVER RUN.
score.py OUTDIR: OUTDIR/ab/<ARM>.<round>.{txt,meta} (run_ab.sh) -> per-pair, per-figure rounds files -> tools/ab.py --noise -> OUTDIR/ab-score.md (every table, the verdict of README.md "Rule"),
OUTDIR/ab.txt ('== A->B metric op' blocks), OUTDIR/weak.txt (one line per weak gating figure; empty = none). Ratio B/A > 1 means B is slower / costlier. Exit 0 = evaluable, 3 = INVALID or WEAK.
Every number in ab-score.md comes from ab.py's output or from these scripted medians (DECISIONS #240 point 9)."""
import glob
import json
import os
import re
import statistics
import subprocess
import sys

H = os.path.dirname(os.path.abspath(__file__))
AB = os.path.join(H, "..", "..", "tools", "ab.py")
NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")
O = os.path.abspath(sys.argv[1])
D = os.path.join(O, "ab")
GATING = ["sql.read1", "cy.read1", "sql.read100", "sql.read5000", "sql.update1", "sql.tx1", "sql.bulk"]
THRESH = 1.30            # README Rule: X (driver 0.4.0) is fast enough when every gating CI upper end is below this against lean
AA = (0.97, 1.03)        # README Rule: the A/A pair X -> Z, median per gating figure
NMIN = 10                # clean pairs per gating figure
PAIRS = [("L", "X", "gating"), ("X", "Z", "control"), ("L", "O", "headline-info"), ("O", "X", "change-0.2.0-to-0.4.0"), ("L", "G", "headline-info"),
         ("L", "P", "reference"), ("L", "B", "reference"), ("L", "M", "reference")]
INFO_METRICS = ["p95_us", "p99_us", "cpu_us"]
SHARED = ("httpx", "httpcore", "h11", "anyio", "attrs", "grpcio", "protobuf", "numpy", "psycopg", "neo4j", "neo4j-rust-ext", "pymongo", "redis", "websockets")
WANT_DRV = {"X": "arcadedb-driver==0.4.0", "Z": "arcadedb-driver==0.4.0", "O": "arcadedb-driver==0.2.0", "G": "arcadedb-driver-grpc==0.4.0"}

runs = {}
for meta in glob.glob(D + "/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 2 or not p[1].isdigit():
        continue
    arm, k = p[0], int(p[1])
    t = open(meta[:-5] + ".txt", errors="replace").read() if os.path.exists(meta[:-5] + ".txt") else ""
    m = re.search(r"^RESULT (\{.*\})\s*$", t, re.M)
    if not m:
        continue
    runs[(arm, k)] = (json.loads(m.group(1)), json.load(open(meta)))
invalid, weak, md, abtxt = [], [], [], []
# ---- identity: shared libraries equal in every arm, each arm's driver is the pinned one, no driver where none belongs ----
libs = {}
for (arm, k), (r, _) in runs.items():
    env = {x.split("==")[0].lower().replace("_", "-"): x.split("==")[1] for x in r.get("env", []) if "==" in x}
    libs.setdefault(arm, set()).add(tuple(sorted((n, v) for n, v in env.items() if n in SHARED)))
    drv = {n: v for n, v in env.items() if n.startswith("arcadedb-driver")}
    want = WANT_DRV.get(arm)
    got = sorted("%s==%s" % (n, v) for n, v in drv.items())
    if (want and want not in got) or (not want and got):
        invalid.append("arm identity: arm %s round %d has drivers %s, expected %s" % (arm, k, got, want or "none"))
shared_sets = set().union(*[s for s in libs.values()]) if libs else set()
if len(shared_sets) > 1:
    invalid.append("arm identity: shared library versions differ between arms or runs: %d distinct sets" % len(shared_sets))
# ---- answers: the HTTP and gRPC arms must give one digest per op ----
dig = {}
for (arm, k), (r, _) in runs.items():
    if arm in ("L", "X", "Z", "O", "G"):
        for op, d in r.get("digests", {}).items():
            if d:
                dig.setdefault(op, {}).setdefault(d, set()).add(arm)
for op, ds in dig.items():
    if len(ds) > 1:
        invalid.append("answers differ for %s: %s" % (op, {d: sorted(a) for d, a in ds.items()}))
fails = {}
for (arm, k), (r, _) in runs.items():
    for op, why in r.get("fail", {}).items():
        fails.setdefault((arm, op), why)


def figure_rows(a, b, metric, op):
    rows = []
    for k in sorted({k for (arm, k) in runs}):
        if (a, k) in runs and (b, k) in runs:
            for arm, label in ((a, "A"), (b, "B")):
                r, meta = runs[(arm, k)]
                v = r["ops"].get(op, {}).get(metric)
                if v is None:
                    break
                rows.append({"round": k, "arm": label, "value": v, "pkg_c": meta["pkg_c"], "throttle_ms": meta["throttle_ms"], "t0": meta["t0"], "t1": meta["t1"], **({"own_pids": meta["own_pids"]} if meta.get("own_pids") else {})})
            else:
                continue
            rows = [x for x in rows if x["round"] != k]
    return rows


def ab(rows, tag):
    p = os.path.join(D, "fig-" + tag + ".jsonl")
    with open(p, "w") as w:
        for x in rows:
            w.write(json.dumps(x) + "\n")
    out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
    abtxt.append("== " + tag + "\n" + out)
    n = re.search(r"clean pairs (\d+)", out)
    m = re.search(r"median ratio B vs A ([\d.]+)\s+95% CI \[([\d.]+), ([\d.]+)\]", out)
    return (int(n.group(1)) if n else 0), (tuple(float(x) for x in m.groups()) if m else None), ("COLLISION" in out and "VERDICT: WEAK" in out)


res = {}
for a, b, role in PAIRS:
    ops = sorted({op for (arm, k), (r, _) in runs.items() if arm == b for op in r["ops"]} & {op for (arm, k), (r, _) in runs.items() if arm == a for op in r["ops"]})
    for op in ops:
        for metric in (["p50_us"] + (INFO_METRICS if role in ("gating", "headline-info", "change-0.2.0-to-0.4.0") else [])):
            rows = figure_rows(a, b, metric, op)
            if len({x["round"] for x in rows}) < 2:
                continue
            n, ci, coll = ab(rows, "%s-%s.%s.%s" % (a, b, metric, op))
            res[(a, b, metric, op)] = (n, ci, coll)
            gate = metric == "p50_us" and ((role == "gating" and op in GATING) or (role == "control" and op in GATING))
            if gate and (n < NMIN or ci is None):
                weak.append("%s->%s %s %s: %d clean pairs (< %d)" % (a, b, metric, op, n, NMIN))
            if gate and coll:
                weak.append("%s->%s %s %s: COLLISION" % (a, b, metric, op))
# ---- the rule ----
verdict, lines = None, []
if not invalid:
    aa_bad = [(op, res[("X", "Z", "p50_us", op)][1]) for op in GATING if ("X", "Z", "p50_us", op) in res and res[("X", "Z", "p50_us", op)][1] and not AA[0] <= res[("X", "Z", "p50_us", op)][1][0] <= AA[1]]
    if aa_bad:
        invalid.append("A/A control X -> Z outside [%.2f, %.2f]: %s" % (AA[0], AA[1], aa_bad))
    gate_res = [(op, res.get(("L", "X", "p50_us", op))) for op in GATING]
    missing = [op for op, v in gate_res if not v or v[1] is None]
    if missing:
        weak.append("gating figures without a result for X: %s (an op that fails or is NA on the driver is its own finding: see `fail`)" % missing)
    elif not weak:
        if all(v[1][2] < THRESH for _, v in gate_res):
            verdict = "FAST ENOUGH: every gating CI upper end < %.2f against lean" % THRESH
        elif any(v[1][1] > THRESH for _, v in gate_res):
            verdict = "SLOW: gating CI lower end > %.2f on %s" % (THRESH, [op for op, v in gate_res if v[1][1] > THRESH])
        else:
            verdict = "GRAY: no gating CI lower end above %.2f and not every upper end below it (one confirmatory rerun, README Rule)" % THRESH
md.append("# ab.py score: official driver 0.4.0 (X) against lean http.client (L), driver 0.2.0 (O), driver-grpc (G), and the compatibility-protocol reference group; unit %s\n" % os.path.basename(O))
md.append("Ratio B / A, > 1 = B slower. Round 0 dropped by ab.py (--noise). Rule: README.md. Gating threshold %.2f, A/A band [%.2f, %.2f], >= %d clean pairs.\n" % (THRESH, AA[0], AA[1], NMIN))
md.append("RUNS: %d client runs, %d rounds. INVALID: %s. WEAK: %s.\n" % (len(runs), len({k for _, k in runs}), invalid or "none", weak or "none"))
md.append("VERDICT (X vs L): " + (verdict or ("INVALID, report nothing" if invalid else "WEAK, rerun (never reported)")) + "\n")
md.append("| pair | role | metric | op | clean pairs | median B/A | 95% CI |\n|---|---|---|---|---|---|---|")
for (a, b, metric, op), (n, ci, coll) in sorted(res.items(), key=lambda kv: (kv[0][0] + kv[0][1], kv[0][2], kv[0][3])):
    role = next(r for x, y, r in PAIRS if x == a and y == b)
    md.append("| %s -> %s | %s | %s | %s | %d | %s | %s |" % (a, b, role, metric, op, n, "%.3f" % ci[0] if ci else "-", "[%.3f, %.3f]" % ci[1:] if ci else "-"))
md.append("\nOps that failed (arm, op): %s" % (json.dumps({"%s %s" % k: v for k, v in sorted(fails.items())}, indent=1) if fails else "none"))
nas = {}
for (arm, k), (r, _) in runs.items():
    for op in r.get("na", []):
        nas.setdefault(arm, set()).add(op)
md.append("\nOps not offered by the arm's client (NA): %s" % ({a: sorted(v) for a, v in sorted(nas.items())} or "none"))
rss = {arm: statistics.median([r["rss_kb"].get("VmHWM", 0) for (a2, k), (r, _) in runs.items() if a2 == arm and k > 0]) / 1024 for arm in {a for a, _ in runs} if any(a2 == arm and k > 0 for (a2, k) in runs)}
md.append("\nPeak RSS of the timed phase (median over runs after round 0, MiB, VmHWM reset at the start; info figure, DECISIONS #240 point 11): %s" % json.dumps({a: round(v, 1) for a, v in sorted(rss.items())}))
open(os.path.join(O, "ab-score.md"), "w").write("\n".join(md) + "\n")
open(os.path.join(O, "ab.txt"), "w").write("\n".join(abtxt))
open(os.path.join(O, "weak.txt"), "w").write("\n".join(weak + invalid) + ("\n" if weak or invalid else ""))
print("\n".join(md[:5]))
sys.exit(3 if invalid or weak else 0)

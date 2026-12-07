#!/usr/bin/env python3
"""REMOVE WHEN: the study (README.md here) is reported or dropped. WRITTEN 2026-11-08, NEVER RUN on this study's data (smoke-tested only on the old study's results and on synthetic copies of them, scratchpad).
score_t.py OUTDIR: OUTDIR/ab/<ARM>.<round>.{txt,meta} (run_ab_t.sh) -> per-pair, per-figure rounds files -> tools/ab.py --noise -> OUTDIR/ab-score.md (every table, the verdict of README.md "Rule"),
OUTDIR/ab.txt ('== A->B metric op' blocks), OUTDIR/weak.txt (one line per weak gating figure and per invalid finding; empty = none), OUTDIR/invalid.txt (the invalid findings only). Ratio B/A > 1 means B is slower / costlier.
Exit 0 = evaluable, 3 = INVALID or WEAK. Every number in ab-score.md comes from ab.py's output or from these scripted medians (DECISIONS #240 point 9).
A copy of ../official-driver-protocol-20261107/score.py. What differs (README.md "What differs from the old study"):
 1. Arms L X T Z. Gating pair L -> T (ratio T/L), threshold 1.30 (unchanged), on FIVE figures: sql.read1 cy.read1 sql.read100 sql.update1 sql.tx1. The other nine ops are reported in every pair and never decide.
 2. Pairs: L -> T (gating), X -> Z (A/A control, ratio Z/X, band [0.97, 1.03] on the five gating figures, unchanged), L -> X (reference: replicates the old study's gating pair, never decides), T -> X (improvement, ratio X/T:
    above 1 means the released driver is slower than the prototype; reported, never decides).
 3. Validity (INVALID = rerun, report nothing): the old four (arm identity, answers differ, A/A control outside the band, COLLISION) with the arm identity extended: every RESULT carries transport_used and transport (client-t); the arm's
    transport_used must be T http.client, L lean, X and Z httpx, the installed arcadedb_driver/__init__.py must hash to the pin of env.sh (INIT_SHA_T, INIT_SHA_X: the two wheels both say 0.4.0), the `transport` option must exist in T
    and only in T, and T's untimed probe must have sent 5 requests over http.client. Answers: one digest per op across L, X, T and Z (so T equals X by digest), plus one explicit line in ab-score.md.
 4. Reported, never gating: calls a stale pooled connection re-sent on T (transport.stale_retries), idle connections at the end."""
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
GATING = ["sql.read1", "cy.read1", "sql.read100", "sql.update1", "sql.tx1"]
THRESH = 1.30            # README Rule: T (prototype, http.client) is fast enough when every gating CI upper end is below this against lean (the standing fairness line, DECISIONS #169 rule 1)
AA = (0.97, 1.03)        # README Rule: the A/A pair X -> Z, median per gating figure
NMIN = 10                # clean pairs per gating figure (DECISIONS #240 repetition standard for effects below 1.3x)
PAIRS = [("L", "T", "gating"), ("X", "Z", "control"), ("L", "X", "reference-0.4.0"), ("T", "X", "improvement")]
INFO_METRICS = ["p95_us", "p99_us", "cpu_us"]
INFO_ROLES = ("gating", "reference-0.4.0", "improvement")
SHARED = ("httpx", "httpcore", "h11", "anyio", "attrs", "grpcio", "protobuf", "numpy", "psycopg", "neo4j", "neo4j-rust-ext", "pymongo", "redis", "websockets")
WANT_DRV = {"X": "arcadedb-driver==0.4.0", "Z": "arcadedb-driver==0.4.0", "T": "arcadedb-driver==0.4.0"}
WANT_TRANSPORT = {"L": "lean", "X": "httpx", "Z": "httpx", "T": "http.client"}
PROBE_REQUESTS = 5       # transport_t.transport_report: query, command, begin, command, commit


def pin(name):
    m = re.search(r"^%s=([0-9a-f]{64})" % name, open(os.path.join(H, "env.sh")).read(), re.M)
    if not m:
        raise SystemExit("score_t.py: %s not found in env.sh" % name)
    return m.group(1)


INIT_SHA = {"X": pin("INIT_SHA_X"), "Z": pin("INIT_SHA_X"), "T": pin("INIT_SHA_T")}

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
# ---- identity: shared libraries equal in every arm, each arm's driver is the pinned one, no driver where none belongs, and the arm's TRANSPORT is the one it is meant to use ----
libs = {}
for (arm, k), (r, _) in sorted(runs.items()):
    env = {x.split("==")[0].lower().replace("_", "-"): x.split("==")[1] for x in r.get("env", []) if "==" in x}
    libs.setdefault(arm, set()).add(tuple(sorted((n, v) for n, v in env.items() if n in SHARED)))
    drv = {n: v for n, v in env.items() if n.startswith("arcadedb-driver")}
    want = WANT_DRV.get(arm)
    got = sorted("%s==%s" % (n, v) for n, v in drv.items())
    if (want and want not in got) or (not want and got):
        invalid.append("arm identity: arm %s round %d has drivers %s, expected %s" % (arm, k, got, want or "none"))
    tr = r.get("transport")
    if arm in WANT_TRANSPORT:
        bad = []
        if not isinstance(tr, dict) or "transport_used" not in r:
            bad.append("no transport record in the RESULT")
        else:
            if r["transport_used"] != WANT_TRANSPORT[arm]:
                bad.append("transport_used %r, expected %r" % (r["transport_used"], WANT_TRANSPORT[arm]))
            if arm in INIT_SHA and tr.get("init_sha") != INIT_SHA[arm]:
                bad.append("arcadedb_driver/__init__.py sha256 %s, expected %s" % (str(tr.get("init_sha"))[:12], INIT_SHA[arm][:12]))
            if arm in ("X", "Z") and tr.get("option_in_signature") is not False:
                bad.append("the released-driver arm has a transport option")
            if arm == "T":
                if tr.get("option_in_signature") is not True:
                    bad.append("the prototype arm has no transport option")
                if tr.get("probe_requests") != PROBE_REQUESTS:
                    bad.append("probe_requests %r, expected %d" % (tr.get("probe_requests"), PROBE_REQUESTS))
        if bad:
            invalid.append("arm identity: transport: arm %s round %d: %s" % (arm, k, "; ".join(bad)))
shared_sets = set().union(*[s for s in libs.values()]) if libs else set()
if len(shared_sets) > 1:
    invalid.append("arm identity: shared library versions differ between arms or runs: %d distinct sets" % len(shared_sets))
# ---- answers: all four arms must give one digest per op (so T equals X, and both equal lean) ----
dig = {}
for (arm, k), (r, _) in runs.items():
    if arm in ("L", "X", "T", "Z"):
        for op, d in r.get("digests", {}).items():
            if d:
                dig.setdefault(op, {}).setdefault(d, set()).add(arm)
for op, ds in sorted(dig.items()):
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
        for metric in (["p50_us"] + (INFO_METRICS if role in INFO_ROLES else [])):
            rows = figure_rows(a, b, metric, op)
            if len({x["round"] for x in rows}) < 2:
                continue
            n, ci, coll = ab(rows, "%s-%s.%s.%s" % (a, b, metric, op))
            res[(a, b, metric, op)] = (n, ci, coll)
            gate = metric == "p50_us" and role in ("gating", "control") and op in GATING
            if gate and (n < NMIN or ci is None):
                weak.append("%s->%s %s %s: %d clean pairs (< %d)" % (a, b, metric, op, n, NMIN))
            if gate and coll:
                weak.append("%s->%s %s %s: COLLISION" % (a, b, metric, op))
# ---- the rule (README.md "Rule") ----
verdict = None
if not invalid:
    aa_bad = [(op, res[("X", "Z", "p50_us", op)][1]) for op in GATING if ("X", "Z", "p50_us", op) in res and res[("X", "Z", "p50_us", op)][1] and not AA[0] <= res[("X", "Z", "p50_us", op)][1][0] <= AA[1]]
    if aa_bad:
        invalid.append("A/A control X -> Z outside [%.2f, %.2f]: %s" % (AA[0], AA[1], aa_bad))
    gate_res = [(op, res.get(("L", "T", "p50_us", op))) for op in GATING]
    missing = [op for op, v in gate_res if not v or v[1] is None]
    if missing:
        weak.append("gating figures without a result for T: %s (an op that fails on the prototype is its own finding: see `fail`)" % missing)
    elif not weak and not invalid:
        if all(v[1][2] < THRESH for _, v in gate_res):
            verdict = "FAST ENOUGH: every gating CI upper end < %.2f against lean" % THRESH
        elif any(v[1][1] > THRESH for _, v in gate_res):
            verdict = "SLOW: gating CI lower end > %.2f on %s" % (THRESH, [op for op, v in gate_res if v[1][1] > THRESH])
        else:
            verdict = "GRAY: no gating CI lower end above %.2f and not every upper end below it (one confirmatory rerun, README Rule)" % THRESH
md.append("# ab.py score: prototype driver with transport http.client (T) against lean http.client (L), released driver 0.4.0 (X) and its copy Z (A/A); unit %s\n" % os.path.basename(O))
md.append("Ratio B / A, > 1 = B slower. Pair L -> T is T/L (gating), X -> Z is Z/X (control), L -> X is X/L (reference, the old study's gating pair), T -> X is X/T (improvement: > 1 = the released driver is slower than the prototype). "
          "Round 0 dropped by ab.py (--noise). Rule: README.md. Gating threshold %.2f on %s, A/A band [%.2f, %.2f], >= %d clean pairs.\n" % (THRESH, GATING, AA[0], AA[1], NMIN))
md.append("RUNS: %d client runs, %d rounds. INVALID: %s. WEAK: %s.\n" % (len(runs), len({k for _, k in runs}), invalid or "none", weak or "none"))
md.append("VERDICT (T vs L): " + (verdict or ("INVALID, report nothing" if invalid else "WEAK, rerun (never reported)")) + "\n")
tx = {}
for (arm, k), (r, _) in runs.items():
    t = r.get("transport") or {}
    s = tx.setdefault(arm, {"runs": 0, "used": set(), "stale_retries": 0, "idle_min": None})
    s["runs"] += 1
    s["used"].add(str(r.get("transport_used")))
    s["stale_retries"] += t.get("stale_retries") or 0
    if t.get("idle_conns_end") is not None:
        s["idle_min"] = t["idle_conns_end"] if s["idle_min"] is None else min(s["idle_min"], t["idle_conns_end"])
md.append("TRANSPORT per arm (from the clients' own live-object check): " + json.dumps({a: {"runs": s["runs"], "transport_used": sorted(s["used"]), "calls_re_sent_on_stale_connection": s["stale_retries"], "min_idle_connections_at_end": s["idle_min"]} for a, s in sorted(tx.items())}) + "\n")
tx_ops = [op for op, ds in dig.items() if any("T" in a for a in ds.values()) and any("X" in a for a in ds.values())]
tx_same = [op for op in tx_ops if any("T" in a and "X" in a for a in dig[op].values())]
md.append("ANSWERS T against X by digest: %d ops digested by both, %d equal (%s)\n" % (len(tx_ops), len(tx_same), ", ".join(sorted(tx_same)) or "-"))
md.append("| pair | role | metric | op | clean pairs | median B/A | 95% CI |\n|---|---|---|---|---|---|---|")
for (a, b, metric, op), (n, ci, coll) in sorted(res.items(), key=lambda kv: (kv[0][0] + kv[0][1], kv[0][2], kv[0][3])):
    role = next(r for x, y, r in PAIRS if x == a and y == b)
    md.append("| %s -> %s | %s | %s | %s | %d | %s | %s |" % (a, b, role, metric, op, n, "%.3f" % ci[0] if ci else "-", "[%.3f, %.3f]" % ci[1:] if ci else "-"))
md.append("\nGating figures at a glance, p50 (generated from the table above): op | T/L (gating) | X/L (reference) | X/T (improvement) | Z/X (control)")


def cell(a, b, op):
    v = res.get((a, b, "p50_us", op))
    return "%.3f [%.3f, %.3f]" % (v[1][0], v[1][1], v[1][2]) if v and v[1] else "-"


for op in GATING:
    md.append("- %s | %s | %s | %s | %s" % (op, cell("L", "T", op), cell("L", "X", op), cell("T", "X", op), cell("X", "Z", op)))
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
open(os.path.join(O, "invalid.txt"), "w").write("\n".join(invalid) + ("\n" if invalid else ""))
print("\n".join(md[:6]))
sys.exit(3 if invalid or weak else 0)

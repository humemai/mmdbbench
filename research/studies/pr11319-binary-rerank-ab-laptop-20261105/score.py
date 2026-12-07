#!/usr/bin/env python3
# REMOVE WHEN: the verdict of PR 11319 is posted on ArcadeData/arcadedb#11319 and recorded in DECISIONS.md.
"""score.py RUNDIR [--mincount]: RUNDIR/<arm>.<metric>.<round>.json (JMH) + .meta -> per-figure rounds jsonl (RUNDIR/fig-*.jsonl) -> tools/ab.py --noise -> RUNDIR/results.json, score.md, verdict.txt and, for SHIP / DROP / GRAY
only, comment.md (the text for PR 11319, generated, never posted by a script). Nothing is typed: every number comes from the files. THE RULE IS THE ONE IN README.md ("Pre-registration"), written 2026-11-05 before any run; do not change it here.

Arms (names as run_ab.sh): ad-BINARY = base engine (A), ad-BINARY-head = PR head engine (B), ad-BINARY-aa = base engine again (Z, the A/A arm), jv-BQ / jv-BQ-head = raw jvector on the base / head classpath (control),
ad-NONE / ad-NONE-head = the NONE path, which the PR also touches on a cache miss (INFO). Ratio = B / A (B = the merge commit, A = its first parent), below 1.00 = B is faster (qps figures are scored with --higher-is-better, ratio of the rates A / B, below 1.00 = faster).
  Gating G   = ad-BINARY-head vs ad-BINARY, lat50 (p50 query latency, us).
  Control C  = jv-BQ-head vs jv-BQ, lat50 (no ArcadeDB code in the call; the jvector jar is byte-identical in both trees).
  A/A Z      = ad-BINARY-aa vs ad-BINARY, lat50.
  Info       = every other figure of every pair (lat95, lat99, qps1, qpsN, ad-NONE lat50/95/99); reported, never decide (a lower end above 1.03 on ad-NONE lat50 is flagged in the text, no effect on the verdict).
Validity (INVALID, exit 2): answer-check.OK missing; identity or arms.txt missing; any COLLISION; the median of Z lat50 outside [0.97, 1.03] with >= 10 clean pairs.
WEAK (exit 3): fewer than 10 clean pairs on G, C or Z, or G's interval wider than 0.06 (high minus low).
Outcomes (exit 0): SHIP = G upper end < 1.00 and C median in [0.97, 1.03]; DROP = G lower end > 1.00; GRAY otherwise.
--mincount prints 'MINCLEAN n' (the fewest clean pairs of G, C and Z lat50: the stopping rule counts pairs, never reads the result) and exits 0. Env SCORE_NOISE=none: no noise file (synthetic rounds)."""
import glob, json, os, re, subprocess, sys

H = os.path.dirname(os.path.abspath(__file__))
AB = os.path.join(H, "../../tools/ab.py")
NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")
BAND = (0.97, 1.03); MINPAIRS = 10; MAXWIDTH = 0.06; NONE_REGRESSION = 1.03
PAIRS = {"gate": ("ad-BINARY", "ad-BINARY-head"), "aa": ("ad-BINARY", "ad-BINARY-aa"), "control": ("jv-BQ", "jv-BQ-head"), "none": ("ad-NONE", "ad-NONE-head")}
STATS = ["lat50", "lat95", "lat99", "qps1", "qpsN"]
DECIDING = [("gate", "lat50"), ("aa", "lat50"), ("control", "lat50")]
ROLE = {"gate": "ad-BINARY, merge vs parent", "aa": "ad-BINARY, parent again vs parent (A/A)", "control": "jv-BQ, merge classpath vs parent classpath (control)", "none": "ad-NONE, merge vs parent (info)"}


def load(o):
    vals = {}
    for f in glob.glob(os.path.join(o, "*.*.*.json")):
        parts = os.path.basename(f).split(".")
        if len(parts) != 4 or not parts[2].isdigit() or not os.path.exists(f[:-5] + ".meta"): continue
        arm, metric, k = parts[0], parts[1], int(parts[2])
        try:
            res = json.load(open(f)); meta = json.load(open(f[:-5] + ".meta")); m = res[0]["primaryMetric"]
        except (ValueError, KeyError, IndexError): continue
        stats = ({"lat50": m["scorePercentiles"]["50.0"], "lat95": m["scorePercentiles"]["95.0"], "lat99": m["scorePercentiles"]["99.0"]} if metric == "lat" else {metric: m["score"]})
        for s, v in stats.items(): vals.setdefault(s, {})[(arm, k)] = (v, meta)
    return vals


def run_ab(o, vals, role, stat, raw):
    a, b = PAIRS[role]; v = vals.get(stat, {})
    rows = [{"round": k, "arm": "A" if arm == a else "B", "value": s, **m} for (arm, k), (s, m) in sorted(v.items(), key=lambda x: x[0][1]) if arm in (a, b)]
    if not (any(r["arm"] == "A" for r in rows) and any(r["arm"] == "B" for r in rows)): return None
    p = os.path.join(o, f"fig-{stat}-{a}-vs-{b}.jsonl")
    with open(p, "w") as fo:
        for r in sorted(rows, key=lambda r: (r["round"], r["arm"])): fo.write(json.dumps(r) + "\n")
    cmd = [sys.executable, AB, p] + (["--noise", NOISE] if NOISE != "none" else []) + (["--higher-is-better"] if stat.startswith("qps") else [])
    out = subprocess.run(cmd, capture_output=True, text=True).stdout
    raw.append(f"== {stat} {a} vs {b}\n{out}")
    n = re.search(r"clean pairs (\d+)", out); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
    return {"n": int(n.group(1)) if n else 0, "med": float(med.group(1)) if med else None, "lo": float(med.group(2)) if med else None, "hi": float(med.group(3)) if med else None,
            "collision": "COLLISION:" in out, "ab_verdict": (re.search(r"VERDICT: (.*)", out) or [0, "none"])[1]}


def decide(res, answer_ok, have_arms):
    """-> (outcome, reasons). res: {(role, stat): figure dict or None}."""
    why = []
    if not answer_ok: why.append("answer-check.OK missing: the engines' answers are not shown equal")
    if not have_arms: why.append("arms.txt (identity record) missing")
    coll = [f"{r}/{s}" for (r, s), x in res.items() if x and x["collision"]]
    if coll: why.append("COLLISION in " + ", ".join(coll))
    z = res.get(("aa", "lat50"))
    if z and z["med"] is not None and z["n"] >= MINPAIRS and not (BAND[0] <= z["med"] <= BAND[1]): why.append(f"A/A median {z['med']:.3f} of lat50 outside [{BAND[0]}, {BAND[1]}]")
    if why: return "INVALID", why
    weak = []
    for key in DECIDING:
        x = res.get(key)
        if x is None or x["med"] is None or x["n"] < MINPAIRS: weak.append(f"{key[0]} {key[1]}: {0 if x is None else x['n']} clean pairs (< {MINPAIRS})")
    g = res.get(("gate", "lat50"))
    if g and g["med"] is not None and g["hi"] - g["lo"] > MAXWIDTH: weak.append(f"gating interval width {g['hi'] - g['lo']:.3f} > {MAXWIDTH}")
    if weak: return "WEAK", weak
    c = res[("control", "lat50")]
    if g["hi"] < 1.0 and BAND[0] <= c["med"] <= BAND[1]: return "SHIP", [f"G upper end {g['hi']:.3f} < 1.00 and control median {c['med']:.3f} in [{BAND[0]}, {BAND[1]}]"]
    if g["lo"] > 1.0: return "DROP", [f"G lower end {g['lo']:.3f} > 1.00 (the merge commit is slower)"]
    if g["hi"] < 1.0: return "GRAY", [f"G upper end {g['hi']:.3f} < 1.00 but control median {c['med']:.3f} outside [{BAND[0]}, {BAND[1]}]"]
    return "GRAY", [f"G interval [{g['lo']:.3f}, {g['hi']:.3f}] contains 1.00"]


def commits(o):
    t = open(os.path.join(o, "arms.txt"), errors="replace").read() if os.path.exists(os.path.join(o, "arms.txt")) else ""
    a = re.search(r"^A \(base.*?commit ([0-9a-f]{40})", t, re.M); b = re.search(r"^B \(PR head.*?commit ([0-9a-f]{40})", t, re.M)
    return (a.group(1) if a else "unknown", b.group(1) if b else "unknown")


def fmt(x): return "-" if not x or x["med"] is None else f"{x['med']:.3f} [{x['lo']:.3f}, {x['hi']:.3f}]"


def main():
    o = os.path.abspath(sys.argv[1]); vals = load(o); raw, res = [], {}
    for role in PAIRS:
        for stat in STATS:
            res[(role, stat)] = run_ab(o, vals, role, stat, raw)
    if "--mincount" in sys.argv:
        ns = [(res.get(k) or {"n": 0})["n"] for k in DECIDING]; print(f"MINCLEAN {min(ns)}"); return 0
    answer_ok = os.path.exists(os.path.join(o, "answer-check.OK")); have_arms = os.path.exists(os.path.join(o, "arms.txt"))
    outcome, why = decide(res, answer_ok, have_arms); ca, cb = commits(o)
    json.dump({f"{r}/{s}": x for (r, s), x in res.items()}, open(os.path.join(o, "results.json"), "w"), indent=1, sort_keys=True)
    open(os.path.join(o, "ab.txt"), "w").write("\n".join(raw))
    lines = [f"# pr11319 score: first parent `{ca}` (A) vs merge commit `{cb}` (B)", "", f"Verdict: **{outcome}**. " + "; ".join(why), "",
             "Ratio B / A at the median of paired rounds with the 95% interval of `tools/ab.py --noise`; below 1.00 means the merge commit is faster. Round 0 dropped. `qps` figures: ratio of the rates A / B.", "",
             "| pair | figure | role | clean pairs | median B/A [95% CI] | ab.py verdict |", "|---|---|---|---|---|---|"]
    for (r, s), x in res.items():
        if x is None: continue
        role = {"gate": "gating" if s == "lat50" else "info", "aa": "A/A" if s == "lat50" else "info (A/A)", "control": "control" if s == "lat50" else "info", "none": "info"}[r]
        lines.append(f"| {ROLE[r]} | {s} | {role} | {x['n']} | {fmt(x)} | {x['ab_verdict']} |")
    nn = res.get(("none", "lat50"))
    if nn and nn["lo"] is not None and nn["lo"] > NONE_REGRESSION: lines += ["", f"FLAG: ad-NONE lat50 lower end {nn['lo']:.3f} > {NONE_REGRESSION}: the NONE path (cache miss branch) is slower with the merge commit. Reported, no effect on the verdict."]
    open(os.path.join(o, "score.md"), "w").write("\n".join(lines) + "\n"); open(os.path.join(o, "verdict.txt"), "w").write(outcome + "\n")
    if outcome in ("SHIP", "DROP", "GRAY"):
        g = res[("gate", "lat50")]; c = res[("control", "lat50")]; z = res[("aa", "lat50")]
        words = {"SHIP": "the merge commit is faster at p50", "DROP": "the merge commit is slower at p50", "GRAY": "the p50 difference is not resolved against the control or the interval contains 1.00"}[outcome]
        cm = [f"Timed A/B of this PR's merge commit `{cb[:10]}` against its first parent `{ca[:10]}` (verify on merge) on the BINARY rerank, laptop, JDK 25, cores 6 and 7, `ab.py --noise`, ABBA rounds with an A/A arm (the base engine again). The harness is the jvgap Java layer: `LSMVectorIndex.findNeighbors(k=10, efSearch=20, rerank=10)` on a BINARY index over `dbpedia-openai3-1536-100000` (100,000 x 1536, cosine), one query per call, one thread, the same database for every arm, the engine jar the only difference between arms.", "",
              f"Result: {outcome}, {words}. p50 latency, merge / parent: {g['med']:.3f} (95% interval [{g['lo']:.3f}, {g['hi']:.3f}], {g['n']} clean pairs). Control (raw jvector `jv-BQ`, same jvector jar, run on each classpath): {c['med']:.3f} [{c['lo']:.3f}, {c['hi']:.3f}]. A/A (parent again / parent): {z['med']:.3f} [{z['lo']:.3f}, {z['hi']:.3f}].", "",
              "The top-10 ids and the raw float bits of the distances were identical for the parent, the merge commit and the parent again on all queries, for the BINARY arm and the NONE arm.", "",
              "| figure | pair | clean pairs | merge / parent, median [95% interval] |", "|---|---|---|---|"]
        for (r, s), x in res.items():
            if x is None or r == "aa": continue
            cm.append(f"| `{s}` | {ROLE[r]} | {x['n']} | {fmt(x)} |")
        cm += ["", "Ratios below 1.00 mean the merge commit is faster; `qps` rows are the ratio of the rates (parent / merge). Generated by script from the run files (`score.py`), rule written before the run."]
        open(os.path.join(o, "comment.md"), "w").write("\n".join(cm) + "\n")
    print("\n".join(lines)); print(f"VERDICT {outcome}")
    return {"SHIP": 0, "DROP": 0, "GRAY": 0, "INVALID": 2, "WEAK": 3}[outcome]


if __name__ == "__main__":
    sys.exit(main())

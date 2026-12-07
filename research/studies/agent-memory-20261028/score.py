#!/usr/bin/env python3
"""REMOVE WHEN: the agent-memory-20261028 study is reported or dropped. score.py OUTDIR: OUTDIR/ab/<unit>.<arm>.<k>.{txt,meta} (run_ab.sh) -> per-pair, per-figure rounds jsonl (arm A = default, arm B = the compared arm,
same unit and round) -> tools/ab.py --noise -> OUTDIR/ab-score.md (tables, the decision of README.md "Rule", the claims it allows), OUTDIR/ab.txt ('== <unit> default -> <arm> <figure>' blocks), OUTDIR/weak.txt (one line per weakness;
empty = not weak). Ratio B/A < 1 means B is faster / cheaper. Exit 0 = evaluable, 3 = WEAK (rerun, never report). Pattern of ../vector-paths-20261028/score.py."""
import glob, json, os, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: synthetic rounds only
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
ARMS = {"n10000": ["default", "par1", "par2", "mbr-low", "mbr-high", "ratio-low", "explicit", "java-default"], "n100000": ["default", "par2", "mbr-high", "ratio-low", "explicit", "java-default"]}   # java-default (amendment 2026-10-30, second): the engine-API arm, run only with ARMS_ONLY=default,java-default; ratio java-default / default < 1 = the bindings cost
DECISIVE = {"par2", "mbr-high", "ratio-low", "explicit", "java-default"}      # the others are negative controls (expected: no difference), they only need n >= 10 on the p50 figure
GATING = ["q_p50_ms", "q_p99_ms"]; REPORTED = ["q_p95_ms", "out_q_p99_ms", "rb_q_p99_ms", "turn_p99_ms", "ins_p99_ms", "loop_wall_s", "cpu_s"]
ONLY = os.environ.get("UNITS_ONLY")
if ONLY: ARMS = {u: a for u, a in ARMS.items() if u in ONLY.split()}
runs, failed = {}, []
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit() or p[0] not in ARMS or p[1] not in ARMS[p[0]]: continue
    unit, arm, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok " + re.escape(f"{unit}.{arm}") + r"\s*$", t, re.M):
        m = re.search(r"^CHECK FAIL .*$", t, re.M); failed.append((unit, arm, k, m.group(0) if m else "no CHECK line")); continue
    runs[(unit, arm, k)] = ({m.group(1): float(m.group(2)) for m in re.finditer(r"^RESULT (\w+) (\S+) \S+", t, re.M)}, json.load(open(meta)))
weak, raw, res = [], [], {}
try: PKGTXT = open(os.path.join(O, "arms.txt")).readline().split(", engine")[0]    # "package native (arcadedb), wheel 26.11.1.dev0" from run_ab.sh (amendment 2026-10-30: both packages)
except OSError: PKGTXT = "package unknown"
md = ["# ab.py score: the agent-memory workload through the bindings (" + PKGTXT + ", engine e353330c5c; re-pinned 2026-10-29), arm B against A = default\n",
      "ab.py --noise, round 0 dropped, ratio B / A, < 1 means B is lower / cheaper. Figures are per run: query latency over the first T turns (all queries of a turn: 1 read-your-writes + 3 from the set), `rb_q_p99_ms` over the queries issued while a rebuild was in progress (only pairs where both arms have such queries).\n",
      "| unit | arm B | figure | clean pairs | median ratio | 95% CI | verdict |", "|---|---|---|---|---|---|---|"]
for u, arms in ARMS.items():
    for b in arms[1:]:
        for name in GATING + REPORTED:
            rows = []
            for k in sorted({k for (uu, a, k) in runs if uu == u}):
                ra, rb = runs.get((u, "default", k)), runs.get((u, b, k))
                if ra is None or rb is None or name not in ra[0] or name not in rb[0] or ra[0][name] <= 0 or rb[0][name] <= 0: continue
                rows += [{"round": k, "arm": "A", "value": ra[0][name], **ra[1]}, {"round": k, "arm": "B", "value": rb[0][name], **rb[1]}]
            if not rows: continue
            p = f"{D}/fig-{u}-{b}-{name}.jsonl"; open(p, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
            out = subprocess.run([sys.executable, AB, p] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
            raw.append(f"== {u} default -> {b} {name}\n{out}")
            n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); mm = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
            med, lo, hi = (float(mm.group(1)), float(mm.group(2)), float(mm.group(3))) if mm else (None, None, None); coll = "COLLISION:" in out
            res[(u, b, name)] = (n, med, lo, hi, coll)
            if n >= 10 and mm: dec = "B lower" if hi < 1.0 else "B higher" if lo > 1.0 else "no detectable difference"
            else: dec = "not evaluable (n < 10)"
            md.append(f"| {u} | {b} | {name} | {n} | {med if mm else '-'} | {'[%s, %s]' % (lo, hi) if mm else '-'} | {dec} |")
            gate = (name == "q_p50_ms") or (name in GATING and b in DECISIVE)
            if gate:
                if n < 10: weak.append(f"{u} {b} {name}: n = {n} < 10 clean pairs")
                elif mm and lo <= 1.0 <= hi and (hi - lo) > 0.10 * med and b in DECISIVE: weak.append(f"{u} {b} {name}: CI [{lo}, {hi}] contains 1.00 and is wider than 0.10 of its median (undecided, imprecise)")
                if coll: weak.append(f"{u} {b} {name}: COLLISION (another timed job overlapped)")
md += ["", "## Per arm (kept rounds >= 1; medians; completeness over ALL kept runs)", "",
       "| unit | arm | runs | reads complete (ryw misses / short reads) | recall@10 min..median | rebuilds (median) | rebuild s | rebuild cores | q p50 ms | q p99 ms | rb q p99 ms | cpu cores | loop wall s |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
complete = {}
for u, arms in ARMS.items():
    for a in arms:
        rr = [v[0] for (uu, aa, k), v in runs.items() if uu == u and aa == a and k >= 1]
        if not rr: continue
        med = lambda nm: statistics.median([v[nm] for v in rr if nm in v]) if any(nm in v for v in rr) else float("nan")
        miss = int(sum(v.get("ryw_miss", 0) for v in rr)); sh = int(sum(v.get("short_reads", 0) for v in rr)); rc = [v["recall10"] for v in rr if "recall10" in v]
        complete[(u, a)] = (miss == 0 and sh == 0)
        md.append(f"| {u} | {a} | {len(rr)} | {'yes' if miss == 0 and sh == 0 else 'NO'} ({miss} / {sh}) | {min(rc):.4f}..{statistics.median(rc):.4f} | {med('rebuilds'):.1f} | {med('rb_total_s'):.1f} | {med('rb_cores'):.2f} | {med('q_p50_ms'):.2f} | {med('q_p99_ms'):.2f} | {med('rb_q_p99_ms'):.2f} | {med('cpu_cores'):.2f} | {med('loop_wall_s'):.0f} |")
md += ["", f"Runs without CHECK ok: {len(failed)}" + ("".join(f"\n- {x[0]}.{x[1]} round {x[2]}: {x[3]}" for x in failed[:10]))]
if failed: weak.append(f"{len(failed)} run(s) without CHECK ok (first: {failed[0][0]}.{failed[0][1]} round {failed[0][2]}: {failed[0][3]})")
md += ["", "## Claims this run may support (generated; only gating figures with n >= 10; README.md \"Claims\")", ""]
for (u, b, name), r in sorted(res.items()):
    if name not in GATING or r[1] is None or r[0] < 10 or b not in DECISIVE: continue
    if b == "java-default": md.append(f"- {u}, engine-API arm java-default against the Python arm default in the same package run, {name}: ratio java/python {r[1]} (95% CI [{r[2]}, {r[3]}], {r[0]} clean pairs): " + ("Java lower: the bindings cost this much." if r[3] < 1.0 else "Java higher." if r[2] > 1.0 else "no detectable bindings cost.") + f" Reads complete in java-default: {'yes' if complete.get((u, b)) else 'NO'}; in default: {'yes' if complete.get((u, 'default')) else 'NO'}."); continue
    md.append(f"- {u}, arm {b} against default, {name}: ratio {r[1]} (95% CI [{r[2]}, {r[3]}], {r[0]} clean pairs): " + ("B lower." if r[3] < 1.0 else "B higher." if r[2] > 1.0 else "no detectable difference.") + f" Reads complete in arm {b}: {'yes' if complete.get((u, b)) else 'NO'}; in default: {'yes' if complete.get((u, 'default')) else 'NO'}.")
md += ["", "**Result: " + ("WEAK, not reportable: rerun on mini or a later night (" + "; ".join(weak[:6]) + (f"; and {len(weak) - 6} more" if len(weak) > 6 else "") + ")." if weak else "evaluable: every gating figure has n >= 10 and no collision; read the decisions above with the README \"Rule\".") + "**"]
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(x + "\n" for x in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)

#!/usr/bin/env python3
"""REMOVE WHEN: the vector-paths-20261028 study is reported or dropped. score.py OUTDIR: OUTDIR/ab/<unit>.<shape>.<k>.{txt,meta} (run_ab.sh) -> per-pair, per-figure rounds jsonl (arm A = the reference shape, arm B = the compared shape,
same unit and round) -> tools/ab.py --noise -> OUTDIR/ab-score.md (tables, the decision of README.md "Rule", the claims it allows), OUTDIR/ab.txt ('== <unit> <A> -> <B> <figure>' blocks), OUTDIR/weak.txt (one line per weakness; empty = not weak).
Ratio B/A < 1 means B is faster. A/A (README 2026-11-06): per unit the reference shape and its -z twin; decisions of the other pairs read the A/A of their unit and figure (reported only if A/A CI inside [0.97, 1.03] or the pair CI wholly outside it; "no difference" only inside the band, else "not resolved"). Exit 0 = evaluable, 3 = WEAK (rerun, never report). Pattern of ../vecparam-107-ab-laptop-20261028/score.py."""
import glob, json, os, random, re, statistics, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); AB = os.path.join(H, "../../tools/ab.py"); NOISE = os.environ.get("SCORE_NOISE") or os.path.expanduser("~/build-scratch/laptop_noise.jsonl")  # SCORE_NOISE=none: synthetic rounds only
O = os.path.abspath(sys.argv[1]); D = os.path.join(O, "ab")
SHAPES = {"none": ["java-api", "java-api-default", "sql-plain", "cypher-search", "cypher-querynodes", "java-api-z"]}   # -z = the A/A arm (README 2026-11-06): the same path as the unit's reference shape, run once more per unit-round
for t in ("t500", "t100", "t10", "t1"): SHAPES[t] = ["java-allow", "sql-filter", "cypher-search-where", "java-allow-z"]
ZREF = {"none": "java-api", **{t: "java-allow" for t in ("t500", "t100", "t10", "t1")}}; BAND = (0.97, 1.03)
SEL = {"none": "unfiltered", "t500": "50% kept", "t100": "10% kept", "t10": "1% kept", "t1": "0.1% kept"}
PAIRS = [("none", "java-api", b) for b in ("java-api-default", "sql-plain", "cypher-search", "cypher-querynodes")] + [("none", "java-api-default", "cypher-search"), ("none", "java-api-default", "cypher-querynodes"), ("none", "sql-plain", "cypher-search")]
for t in ("t500", "t100", "t10", "t1"): PAIRS += [(t, "java-allow", "sql-filter"), (t, "java-allow", "cypher-search-where"), (t, "sql-filter", "cypher-search-where")]
AAP = [(u, ZREF[u], ZREF[u] + "-z") for u in ("none", "t500", "t100", "t10", "t1")]; PAIRS = AAP + PAIRS   # A/A pairs first: the pairs below read the A/A of their unit and figure
FIGS = ["p50_ms", "p95_ms", "p99_ms"]
ONLY = os.environ.get("UNITS_ONLY")
if ONLY: PAIRS = [p for p in PAIRS if p[0] in ONLY.split()]
runs, failed = {}, []
for meta in glob.glob(f"{D}/*.meta"):
    p = os.path.basename(meta)[:-5].split(".")
    if len(p) != 3 or not p[2].isdigit() or p[0] not in SHAPES or p[1] not in SHAPES[p[0]]: continue
    u, s, k = p[0], p[1], int(p[2]); f = meta[:-5] + ".txt"
    if not os.path.exists(f): continue
    t = open(f, errors="replace").read()
    if not re.search(r"^CHECK ok " + re.escape(f"{u}.{s}") + r"\s*$", t, re.M):
        m = re.search(r"^CHECK FAIL .*$", t, re.M); failed.append((u, s, k, m.group(0)[:200] if m else "no CHECK line")); continue
    fig = {m.group(1): float(m.group(2)) for m in re.finditer(r"^FIG (\w+) (\S+)\s*$", t, re.M)}
    ef = re.search(r"^INFO \S+ ef (.*?); entries", t, re.M)
    runs[(u, s, k)] = (fig, json.load(open(meta)), ef.group(1) if ef else "?")
def boot(xs, seed=1, n=10000):
    rnd = random.Random(seed); m = len(xs); ms = sorted(statistics.median([xs[rnd.randrange(m)] for _ in range(m)]) for _ in range(n)); return ms[int(0.025 * n)], ms[int(0.975 * n) - 1]
weak, raw, res, md, decs, rcs = [], [], {}, [], {}, {}
md += ["# ab.py score: per-path cost of a top-10 vector query, ArcadeDB main e353330c5c, 100k SIFT128 EUCLIDEAN, cores 6,7\n",
       "ab.py --noise, round 0 dropped. A pair = reference shape A and compared shape B of the same unit and round (README.md \"Pairs\"). Ratio B/A: < 1 means B is faster. `diff_us` = median over the clean rounds of (B - A) in microseconds, with a bootstrap 95% interval of that median (seed 1, 10000 resamples).\n",
       "| unit | A -> B | figure | clean pairs | median ratio B/A | 95% CI | diff_us (95% CI) | decision |", "|---|---|---|---|---|---|---|---|"]
for (u, a, b) in PAIRS:
    for fg in FIGS:
        rows, byk = [], {}
        for k in sorted({k for (uu, s, k) in runs if uu == u}):
            ra, rb = runs.get((u, a, k)), runs.get((u, b, k))
            if ra is None or rb is None or fg not in ra[0] or fg not in rb[0] or ra[0][fg] <= 0 or rb[0][fg] <= 0: continue
            rows += [{"round": k, "arm": "A", "value": ra[0][fg], **ra[1]}, {"round": k, "arm": "B", "value": rb[0][fg], **rb[1]}]; byk[k] = rb[0][fg] - ra[0][fg]
        if not rows: continue
        pth = f"{D}/fig-{u}-{a}--{b}-{fg}.jsonl"; open(pth, "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
        out = subprocess.run([sys.executable, AB, pth] + ([] if NOISE == "none" else ["--noise", NOISE]), capture_output=True, text=True).stdout
        raw.append(f"== {u} {a} -> {b} {fg}\n{out}")
        n = int((re.search(r"clean pairs (\d+)", out) or [0, 0])[1]); med = re.search(r"median ratio B vs A ([\d.]+)  95% CI \[([\d.]+), ([\d.]+)\]", out)
        dropped = {int(x) for x in re.findall(r"dropped round (\d+)", out)} | {int(x) for x in re.findall(r"round (\d+) unpaired", out)}
        diffs = [v * 1000 for k, v in byk.items() if k >= 1 and k not in dropped]
        dm = statistics.median(diffs) if diffs else None; dci = boot(diffs) if len(diffs) >= 2 else (None, None)
        coll = "COLLISION:" in out
        r = (n, float(med.group(1)) if med else None, float(med.group(2)) if med else None, float(med.group(3)) if med else None, coll); res[(u, a, b, fg)] = r
        isaa = (u, a, b) in AAP; z = None if isaa else res.get((u, ZREF[u], ZREF[u] + "-z", fg))
        if r[1] is None: dec = "not evaluable"
        elif n < 10: dec = "not evaluable (n < 10)"
        elif isaa: dec = "A/A clean" if BAND[0] <= r[2] and r[3] <= BAND[1] else "A/A noisy"
        elif z is None or z[1] is None or z[0] < 10 or z[4]: dec = "not reported (no evaluable A/A)"
        elif not (BAND[0] <= z[2] and z[3] <= BAND[1]) and not (r[3] < z[2] or r[2] > z[3]): dec = "not reported (A/A noisy, CI [%s, %s] overlaps)" % (z[2], z[3])
        else: dec = "B faster" if r[3] < 1.0 else "B slower" if r[2] > 1.0 else "no difference" if BAND[0] <= r[2] and r[3] <= BAND[1] else "not resolved"
        decs[(u, a, b, fg)] = dec
        if fg == "p50_ms":
            if r[1] is None or n < 10: weak.append(f"{u} {a} -> {b} p50: {n} clean pairs (need 10)")
            elif coll: weak.append(f"{u} {a} -> {b} p50: COLLISION (another timed job overlapped; tools/ab.py)")
            elif not isaa and r[2] <= 1.0 <= r[3] and (r[3] - r[2]) / r[1] > 0.10: weak.append(f"{u} {a} -> {b} p50: CI [{r[2]}, {r[3]}] contains 1.00 and is wider than 0.10 of its median")
            if dec.startswith("not reported"): weak.append(f"{u} {a} -> {b} p50: {dec}")
        ds = "-" if dm is None else ("%.1f" % dm if dci[0] is None else "%.1f ([%.1f, %.1f])" % (dm, dci[0], dci[1]))
        md.append(f"| {SEL[u]} | {a} -> {b} | {fg} | {n} | {med.group(1) if med else '-'} | {'[%s, %s]' % (med.group(2), med.group(3)) if med else '-'} | {ds} | {dec} |")
md += ["", "## Per shape (kept rounds >= 1; medians; recall is exact-truth recall@10 and must not differ between runs of one shape)", "",
       "| unit | shape | efSearch it ran with | recall@10 (min..max over runs) | rows/query | p50 ms | p95 ms | p99 ms | runs |", "|---|---|---|---|---|---|---|---|---|"]
for u, shs in SHAPES.items():
    if ONLY and u not in ONLY.split(): continue
    for s in shs:
        rr = [v for (uu, ss, k), v in runs.items() if uu == u and ss == s and k >= 1]
        if not rr: continue
        med = lambda nm: statistics.median([v[0][nm] for v in rr if nm in v[0]])
        rc = [v[0]["recall10"] for v in rr]
        rcs[(u, s)] = (min(rc), max(rc))
        if max(rc) - min(rc) > 1e-9: weak.append(f"{u} {s}: recall differs between runs ({min(rc):.4f}..{max(rc):.4f}): the index or the query path is not deterministic")
        md.append(f"| {SEL[u]} | {s} | {rr[0][2]} | {min(rc):.4f}..{max(rc):.4f} | {med('rows_mean'):.2f} | {med('p50_ms'):.4f} | {med('p95_ms'):.4f} | {med('p99_ms'):.4f} | {len(rr)} |")
md += ["", f"Runs without CHECK ok: {len(failed)}" + ("".join(f"\n- {x[0]}.{x[1]} round {x[2]}: {x[3]}" for x in failed[:10]))]
if failed: weak.append(f"{len(failed)} run(s) without CHECK ok (first: {failed[0][0]}.{failed[0][1]} round {failed[0][2]}: {failed[0][3]})")
for u in ZREF:
    if (u, ZREF[u]) in rcs and (u, ZREF[u] + "-z") in rcs and abs(rcs[(u, ZREF[u])][0] - rcs[(u, ZREF[u] + "-z")][0]) > 1e-9: weak.append(f"{u}: recall of {ZREF[u]} and of its A/A arm differ ({rcs[(u, ZREF[u])]} vs {rcs[(u, ZREF[u] + '-z')]}): the same path must give the same answers")
md += ["", "## Claims this run may support (generated; only pairs that are evaluable on p50 and not weak; README.md \"Claims\")", ""]
for (u, a, b) in PAIRS:
    r = res.get((u, a, b, "p50_ms")); dec = decs.get((u, a, b, "p50_ms"))
    if (u, a, b) in AAP or not r or r[1] is None or r[0] < 10 or dec not in ("B faster", "B slower", "no difference", "not resolved"): continue
    md.append(f"- {SEL[u]}: {b} against {a} at p50: ratio {r[1]} (95% CI [{r[2]}, {r[3]}], {r[0]} clean pairs): {dec}.")
md += ["", "**Result: " + ("WEAK, not reportable: rerun on mini or a later night (" + "; ".join(weak[:6]) + (f"; and {len(weak) - 6} more" if len(weak) > 6 else "") + ")." if weak else "evaluable: every gating figure has n >= 10, no collision and a usable A/A; read the decisions above by the README rule.") + "**", "", ("WEAK: " + "; ".join(weak)) if weak else "ok"]
open(f"{O}/ab-score.md", "w").write("\n".join(md) + "\n"); open(f"{O}/ab.txt", "w").write("\n".join(raw)); open(f"{O}/weak.txt", "w").write("".join(x + "\n" for x in weak))
print("\n".join(md)); sys.exit(3 if weak else 0)

#!/usr/bin/env python3
"""score_ref.py REFDIR STAGE1DIR [GRIDFILE]: tables for the LanceDB and Lucene REFERENCE arms (run_ref.sh logs in REFDIR) next to the screen's stage-1 rows
(out-stage1: jvector PQ / BQ / NVQ and ArcadeDB). Stdlib only. Prints markdown; the full recall grids go to GRIDFILE if given.
Bucket = compression of the in-memory codes vs fp32 (4*dim bytes per vector): x = 4*dim / nominal code bytes. jvector NVQ = PQ-walk codes (S) + NVQ re-rank
vectors, so it sits in the bucket of its PQ S. Candidates = how many vectors are re-ranked with the full-precision vectors: jvector and Lucene rerankK
= max(10*R, E) (E = beam), Lance = 10 * refine_factor (its beam / nprobes is a separate knob, so the best over nprobes / ef is taken). Columns:
'50' = 50 re-ranked candidates (jvector R5 with E<=50 (the default beam counts as 20), Lucene R5 E<=50, Lance refine 5), '100' = 100 (jvector R5 E=100 or R10 E<=100,
Lucene the same, Lance refine 10), 'no' = no re-rank (jvector R0, Lucene R0, Lance no refine_factor), 'grid' = best over the whole grid (nprobes <= 100, E <= 400).
ArcadeDB rows are its fixed behaviour (PRODUCT: engine default rerank; INT8 / BINARY own) and appear in 'grid' only."""
import collections, glob, json, os, re, sys

ref, st1 = sys.argv[1], sys.argv[2]
gridfile = sys.argv[3] if len(sys.argv) > 3 else None


def rows(d):
    for f in sorted(glob.glob(os.path.join(d, "*.log"))):
        for l in open(f, errors="replace"):
            if l.startswith("RESULT {"):
                try: yield json.loads(l[7:])
                except ValueError: pass


def cellkey(name):
    b, _, n = name.rpartition("-"); return (b, int(n))


REF = collections.defaultdict(lambda: collections.defaultdict(lambda: {"q": []}))
for r in rows(ref):
    d = REF[cellkey(r["dataset"])][(r["engine"], r["arm"])]; d["dim"], d["n"] = r["dim"], r["n"]
    if r["phase"] in ("build", "mem"): d[r["phase"]] = r
    elif r["phase"] == "query": d["q"].append(r)
    elif r["phase"] == "fail": d["fail"] = r["error"]
NOMINAL = {"FP32": lambda dim: 4 * dim, "SQ8": lambda dim: dim, "SQ7": lambda dim: dim, "SQ4": lambda dim: dim / 2, "BBQ1": lambda dim: dim / 8, "BBQ2": lambda dim: dim / 4}
ST = collections.defaultdict(lambda: collections.defaultdict(list))
for r in rows(st1):
    if r.get("phase") == "query": ST[(r["dataset"], r["n"])][(r["engine"], r["arm"], r.get("rerank"))].append((r["ef"], r["recall10"]))

mib = lambda b: "-" if b is None else f"{b / 1048576:.0f}"
rf = lambda r: r.get("refine") if r["engine"] == "lancedb" else r.get("rerank")
cand = lambda r: (10 * r["refine"] if r["refine"] else 10) if r["engine"] == "lancedb" else r["cand"]


def knob(r):
    if r["engine"] == "lancedb": return (f"ef{r['ef']}" if r.get("ef") else f"np{r['nprobes']}") + (f" rf{r['refine']}" if r["refine"] else "")
    return f"E{r['ef']} R{r['rerank']}"


def mx(vals): vals = list(vals); return max(vals) if vals else None


f3 = lambda v: "-" if v is None else f"{v:.3f}"
out = []; P = out.append; grid = []
for c in sorted(REF):
    d0 = next(iter(REF[c].values())); dim, n = d0["dim"], d0["n"]; fp32 = 4 * dim
    P(f"\n## {c[0]} n={c[1]} (dim {dim}): LanceDB and Lucene reference arms, recall@10 vs the screen's exact truth")
    P("| engine | arm | nominal code B/vec (x vs fp32) | measured code B/vec | index B/vec on disk (+raw vectors) | build s (info) | VmHWM after index MiB | VmHWM after queries MiB | recall, no re-rank | recall, 50 cand | recall, 100 cand | best over grid (knob) |")
    P("|---|---|---|---|---|---|---|---|---|---|---|---|")
    B = []
    arms = sorted(REF[c], key=lambda k: (k[0], -(REF[c][k]["build"]["nominal_code_bytes_per_vec"] if k[0] == "lancedb" and "build" in REF[c][k] else NOMINAL.get(k[1], lambda x: 0)(dim)), k[1]))
    for key in arms:
        d = REF[c][key]
        if "fail" in d: P(f"| {key[0]} | {key[1]} | - | - | - | - | - | - | FAILED: {d['fail'][:80]} | | | |"); continue
        if "build" not in d or not d["q"]: P(f"| {key[0]} | {key[1]} | incomplete | | | | | | | | | |"); continue
        b, m, q = d["build"], d.get("mem", {}), d["q"]
        nom = b["nominal_code_bytes_per_vec"] if key[0] == "lancedb" else NOMINAL[key[1]](dim)
        no = mx(r["recall10"] for r in q if not rf(r)); c50 = mx(r["recall10"] for r in q if rf(r) and cand(r) == 50); c100 = mx(r["recall10"] for r in q if rf(r) and cand(r) == 100)
        best = max(q, key=lambda r: r["recall10"])
        if key[0] == "lancedb": meas = "-"; idx = f"{b['index_bytes'] / n:.0f} (+{b['data_bytes'] / n:.0f})"; h1 = b["vmhwm_after_index"]
        else:
            veq = b["files"].get("veq"); meas = f"{veq / n:.1f}" if veq else "-"; raw = b["files"].get("vec", 0); idx = f"{(b['db_bytes'] - raw) / n:.0f} (+{raw / n:.0f})"; h1 = b["vmhwm_after_build"]
        P(f"| {key[0]} | {key[1]} | {nom:.0f} ({fp32 / nom:.0f}x) | {meas} | {idx} | {b['build_s']} | {mib(h1)} | {mib(m.get('vmhwm_after_query'))} | {f3(no)} | {f3(c50)} | {f3(c100)} | {best['recall10']:.3f} ({knob(best)}) |")
        B.append((round(fp32 / nom), key[0], key[1], c50, c100, no, best["recall10"]))
        for r in sorted(q, key=lambda r: (rf(r) or 0, r.get("nprobes") or 0, r["ef"] or 0)): grid.append(f"| {c[0]} {c[1]} | {key[0]} {key[1]} | {knob(r)} | {r['recall10']:.4f} |")
    # stage-1 rows of the same cell
    for arm in sorted({k[1] for k in ST[c]}):
        if arm in ("FP32", "NONE"): continue
        if arm.startswith("PQ") or arm.startswith("NVQ"): nom = int(re.sub(r"\D", "", arm))
        elif arm in ("BQ", "BINARY"): nom = dim / 8
        elif arm == "INT8": nom = dim
        else: continue
        for eng in ("jvector", "arcadedb"):
            if eng == "jvector":
                pts = {R: ST[c].get(("jvector", arm, R), []) for R in (0, 5, 10)}
                if not any(pts.values()): continue
                jc = lambda R, ef: max(10 * max(R, 1), ef or 20)
                c50 = mx(rc for R in (5, 10) for ef, rc in pts[R] if jc(R, ef) == 50); c100 = mx(rc for R in (5, 10) for ef, rc in pts[R] if jc(R, ef) == 100)
                no = mx(rc for _, rc in pts[0]); best = mx(rc for R in (5, 10) for _, rc in pts[R])
                B.append((round(fp32 / nom), eng, arm, c50, c100, no, best))
            elif ST[c].get(("arcadedb", arm, None)):
                best = mx(rc for _, rc in ST[c][("arcadedb", arm, None)]); B.append((round(fp32 / nom), eng, arm, None, None, None, best))
    P(f"\n### {c[0]} n={c[1]}: recall@10 per compression bucket (jvector and ArcadeDB = the screen's stage-1 rows; LanceDB and Lucene = reference arms)")
    P("| x vs fp32 | engine | arm | recall, 50 re-ranked cand | 100 cand | no re-rank | best over grid |"); P("|---|---|---|---|---|---|---|")
    for t in sorted(B, key=lambda t: (-t[0], t[1], t[2])): P(f"| {t[0]}x | {t[1]} | {t[2]} | {f3(t[3])} | {f3(t[4])} | {f3(t[5])} | {f3(t[6])} |")
    P("\nGap per bucket = best reference arm minus best jvector arm of the same bucket (positive = the reference arm is ahead):")
    for rat in sorted({t[0] for t in B}, reverse=True):
        for idx, lab in ((3, "50 cand"), (5, "no re-rank")):
            jv = [t for t in B if t[0] == rat and t[1] == "jvector" and t[idx] is not None]; rr = [t for t in B if t[0] == rat and t[1] in ("lancedb", "lucene") and t[idx] is not None]
            if jv and rr:
                j = max(jv, key=lambda t: t[idx]); r_ = max(rr, key=lambda t: t[idx])
                P(f"- {rat}x, {lab}: jvector {j[2]} {j[idx]:.3f} vs {r_[1]} {r_[2]} {r_[idx]:.3f}: {r_[idx] - j[idx]:+.3f}")
print("\n".join(out))
if gridfile:
    with open(gridfile, "w") as f: f.write("| cell | arm | knob | recall@10 |\n|---|---|---|---|\n" + "\n".join(grid) + "\n")

#!/usr/bin/env python3
"""jvgap_official.py: the reported tables of the jvgap study (README "ArcadeDB vs raw jvector after #11006 and #11103"), generated from the result files.

Reads, per cell, ~/build-scratch/vector-quant-screen/layer1-out-main-614090f38f/<cell>/ab/fig-<stat>-<A>-vs-<B>.jsonl (written by to_jsonl_java.py), results.jsonl and ab.txt,
runs tools/ab.py --noise (the noise file and flags of to_jsonl_java.py --clean: the same --noise ~/build-scratch/laptop_noise.jsonl, --higher-is-better for qps) on a copy of each figure,
and writes jvgap-official.md next to this file.

Direction (the pre-registered rule): ratio = ArcadeDB / jvector, above 1.00 = ArcadeDB slower. ab.py prints "median ratio B vs A" = B/A for time and A/B for rate, so ArcadeDB must be arm B and jvector arm A.
For every cross-engine pair the script reads which arm is A in the figure file and swaps the labels only when A is the ArcadeDB arm (never inverts a printed ratio). The per-arm medians of the raw
p50 values are printed beside the ratio, so the direction can be read from the data. Same-engine pairs (ad-NONE vs ad-BINARY, jv-FP32 vs jv-BQ, the A/A) keep their file orientation and say so.
Verdicts, validity and the comparison with the earlier build come from the rule text by code (README, "Verdict rule" and "Validity before verdict"); the earlier figures are parsed from the README table.

Run: uv run --no-project python jvgap_official.py   (about a minute: ab.py loads the noise log once per figure)
"""
import json, os, re, statistics, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.expanduser("~/build-scratch/vector-quant-screen/layer1-out-main-614090f38f")
AB = os.path.expanduser("~/repos/humemai/arcadedb-embedded-python/.notes/bench/tools/ab.py")
NOISE = os.path.expanduser("~/build-scratch/laptop_noise.jsonl")
CELLS = ["sift128-100000", "dbpedia-openai3-1536-100000"]
# cross-engine gating pairs: (cell, ArcadeDB arm, jvector arm, label)
GATING = [("sift128-100000", "ad-NONE", "jv-FP32", "full precision"), ("dbpedia-openai3-1536-100000", "ad-NONE", "jv-FP32", "full precision"),
          ("dbpedia-openai3-1536-100000", "ad-BINARY", "jv-BQ", "1 bit")]
STATS = ["lat50", "lat95", "lat99", "qps1", "qpsN"]
ROLE = {"lat50": "gating (p50)", "lat95": "info", "lat99": "info", "qps1": "info", "qpsN": "info"}


def run_ab(rows, stat):
    """ab.py on a list of rows (labels A/B already set); returns the parsed output."""
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "fig.jsonl")
        with open(p, "w") as o:
            for r in rows:
                o.write(json.dumps(r) + "\n")
        cmd = [sys.executable, AB, p, "--noise", NOISE] + (["--higher-is-better"] if stat.startswith("qps") else [])
        txt = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
    m = re.search(r"clean pairs (\d+), dropped (\d+)", txt)
    r = re.search(r"median ratio B vs A ([0-9.]+)\s+95% CI \[([0-9.]+), ([0-9.]+)\]", txt)
    return {"n": int(m.group(1)), "dropped": int(m.group(2)), "med": float(r.group(1)) if r else None, "lo": float(r.group(2)) if r else None,
            "hi": float(r.group(3)) if r else None, "collision": "COLLISION" in txt, "raw": txt}


def figs(cell):
    d = f"{OUT}/{cell}/ab"
    found = {}
    for f in sorted(os.listdir(d)):
        m = re.fullmatch(r"fig-(lat50|lat95|lat99|qps1|qpsN)-(.+)-vs-(.+)\.jsonl", f)
        if m:
            found[(m.group(1), m.group(2), m.group(3))] = os.path.join(d, f)
    return found


def old_ab_block(cell, stat, a, b):
    """ratio and CI the study's own ab.txt printed for the figure (to check that the rerun on the file reproduces it)."""
    txt = open(f"{OUT}/{cell}/ab/ab.txt").read()
    m = re.search(rf"== {stat}-{re.escape(a)}-vs-{re.escape(b)}\n.*?median ratio B vs A ([0-9.]+)\s+95% CI \[([0-9.]+), ([0-9.]+)\]", txt, re.S)
    return (float(m.group(1)), float(m.group(2)), float(m.group(3))) if m else None


def arm_median(rows, arm_label):
    v = [r["value"] for r in rows if r["arm"] == arm_label and r["round"] > 0]
    return statistics.median(v) if v else None


def earlier():
    """the README table of earlier builds: (build, cell, pair, ratio, lo, hi)."""
    out = []
    for line in open(f"{HERE}/README.md"):
        m = re.match(r"\| (main \S+(?: \([^)]*\))?) \| (\S+) \| ([^|]+?) \| ([0-9.]+) \[([0-9.]+), ([0-9.]+)\] \|", line)
        if m:
            out.append((m.group(1), m.group(2), m.group(3).strip(), float(m.group(4)), float(m.group(5)), float(m.group(6))))
    return out


def calib(cell):
    res = {}
    for line in open(f"{OUT}/{cell}/results.jsonl"):
        r = json.loads(line)
        if r.get("phase") == "calib":
            res[r["arm"]] = r
    return res


def beam(arm, ef, rr, k=10):
    """effective walk width (the rerankK of GraphSearcher.search), from the code read in the README section; ef > 0 only (the calibrated settings)."""
    if arm.startswith("jv-"):
        return max(k * max(rr, 1), ef)                       # JvArm.java:110-111, 120: search(ssp, 10, rerankK)
    if arm == "ad-BINARY":
        fetch = max(k * max(1, rr), ef)                      # LSMVectorIndex.java:9319-9320: candidatesToFetch
        return max(fetch, ef)                                 # :9066-9068 searchBeam(k=fetch, ef): max(k, ef); walk topK = fetch
    return max(k, ef)                                         # ad-NONE: searchBeam(10, ef)


def main():
    md = []
    P = md.append
    results = {}   # (cell, ad, jv, stat) -> parsed ; plus control and info lines
    lines = {}     # cell -> list of table rows
    checks = []
    for cell in CELLS:
        F = figs(cell)
        rows_out = []
        for (stat, a, b), path in sorted(F.items(), key=lambda kv: (STATS.index(kv[0][0]), kv[0][1], kv[0][2])):
            rows = [json.loads(l) for l in open(path) if l.strip()]
            cross = (a.startswith("jv-") and b.startswith("ad-")) or (a.startswith("ad-") and b.startswith("jv-"))
            swapped = False
            if cross and a.startswith("ad-"):   # ArcadeDB must be B: swap the labels, never the printed ratio
                rows = [{**r, "arm": "B" if r["arm"] == "A" else "A"} for r in rows]
                a, b, swapped = b, a, True
            r = run_ab(rows, stat)
            # reproduction check against the study's own ab.txt (same orientation only)
            if not swapped:
                old = old_ab_block(cell, stat, a, b)
                checks.append((cell, stat, a, b, old, (r["med"], r["lo"], r["hi"]), old == (r["med"], r["lo"], r["hi"])))
            med = {l: arm_median(rows, l) for l in "AB"}
            kind = "ArcadeDB / jvector" if cross else ("same engine, as filed" if a[:2] == b[:2] else "other")
            if a == "ad-NONE" and b == "ad-NONE-AA":
                kind = "A/A control"
            r.update({"stat": stat, "a": a, "b": b, "cross": cross, "swapped": swapped, "kind": kind, "med_A": med["A"], "med_B": med["B"]})
            rows_out.append(r)
            results[(cell, a, b, stat)] = r
        lines[cell] = rows_out

    P("# jvgap official tables (generated by `jvgap_official.py`; do not edit by hand)")
    P("")
    P(f"Source: `{OUT.replace(os.path.expanduser('~'), '~')}/<cell>/ab/fig-*.jsonl`, `ab.py --noise {NOISE.replace(os.path.expanduser('~'), '~')}` (plus `--higher-is-better` for qps). Build `614090f38f`. "
      "Direction of the rule: ratio = ArcadeDB / jvector, above 1.00 = ArcadeDB slower. `ab.py` prints B/A for time and A/B for rate, so ArcadeDB is arm B and jvector arm A in every cross-engine row; "
      "the labels were swapped only where a figure file had them the other way round "
      f"({sum(1 for c in CELLS for r in lines[c] if r['swapped'])} of {sum(1 for c in CELLS for r in lines[c] if r['cross'])} cross-engine figures).")
    P("")
    # reproduction
    ok = [c for c in checks if c[6]]
    P(f"Reproduction: {len(ok)} of {len(checks)} unswapped figures give exactly the ratio and interval printed in the study's own `ab.txt`." +
      ("" if len(ok) == len(checks) else " Differences: " + "; ".join(f"{c[0]} {c[1]} {c[2]}-vs-{c[3]} study {c[4]} now {c[5]}" for c in checks if not c[6])))
    P("")
    for cell in CELLS:
        cal = calib(cell)
        P(f"## {cell}")
        P("")
        P("Calibrated settings (matched recall, from `results.jsonl`; effective walk width = rerankK of `GraphSearcher.search`, derived from the code, see the README section):")
        P("")
        P("| arm | ef | rerank | recall@10 | effective walk width |")
        P("|---|---|---|---|---|")
        for arm in ["jv-FP32", "ad-NONE", "jv-BQ", "ad-BINARY"]:
            if arm in cal:
                c = cal[arm]
                P(f"| {arm} | {c['ef']} | {c['rerank']} | {c['recall10']} | {beam(arm, c['ef'], c['rerank'])} |")
        P("")
        P("| figure | pair, B / A (ratio = B / A for time, A / B for rate, above 1 = B worse) | role | A median | B median | clean pairs | ratio [95% CI] |")
        P("|---|---|---|---|---|---|---|")
        for r in lines[cell]:
            role = ROLE[r["stat"]] if r["cross"] and r["stat"] == "lat50" else ("control" if r["kind"] == "A/A control" and r["stat"] == "lat50" else "info")
            if r["cross"] and r["stat"] == "lat50":
                role = "gating"
            pair = f"{r['b']} / {r['a']}"
            unit = "us" if r["stat"].startswith("lat") else "ops/s"
            P(f"| {r['stat']} | {pair} ({r['kind']}) | {role} | {r['med_A']:.1f} {unit} | {r['med_B']:.1f} {unit} | {r['n']} | {r['med']:.3f} [{r['lo']:.3f}, {r['hi']:.3f}]"
              + (" COLLISION" if r["collision"] else "") + " |")
        P("")

    # verdicts
    P("## Verdicts by the pre-registered rule")
    P("")
    P("Validity (README, \"Validity before verdict\"): the A/A p50 interval of each cell lies inside [0.97, 1.03], no COLLISION, at least 10 clean pairs on every gating figure, gating interval width at most 0.08.")
    P("")
    P("| cell | A/A p50 | inside [0.97, 1.03] |")
    P("|---|---|---|")
    valid = True
    for cell in CELLS:
        aa = results[(cell, "ad-NONE", "ad-NONE-AA", "lat50")]
        inside = 0.97 <= aa["lo"] and aa["hi"] <= 1.03
        valid &= inside and not aa["collision"]
        P(f"| {cell} | {aa['med']:.3f} [{aa['lo']:.3f}, {aa['hi']:.3f}] ({aa['n']} clean pairs) | {'yes' if inside else 'NO (INVALID)'} |")
    P("")
    prior = earlier()
    P("| cell | pair (ArcadeDB / jvector, p50) | clean pairs | width | ratio [95% CI] | verdict | earlier build figure | change |")
    P("|---|---|---|---|---|---|---|---|")
    for cell, ad, jv, label in GATING:
        r = results[(cell, jv, ad, "lat50")]
        width = r["hi"] - r["lo"]
        weak = r["n"] < 10 or width > 0.08 or r["collision"]
        if r["lo"] > 1.0:
            verdict = "HOLDS (interval excludes 1.00, ArcadeDB slower)"
        elif r["hi"] < 1.0:
            verdict = "CLOSED (ArcadeDB faster)"
        else:
            verdict = "CLOSED (interval includes 1.00)"
        if verdict.startswith("CLOSED") and r["lo"] >= 0.97 and r["hi"] <= 1.03:
            verdict += ", parity"
        elif verdict.startswith("CLOSED") and r["lo"] <= 1.0 <= r["hi"]:
            verdict += ", not distinguishable from 1.00 at this resolution"
        if weak:
            verdict = "WEAK: " + verdict
        if not valid:
            verdict = "INVALID: " + verdict
        old = [p for p in prior if p[1] == cell and p[2].replace("full precision, ", "").replace("1 bit, ", "").startswith(ad + " / " + jv)]
        olds = "; ".join(f"{p[0]}: {p[3]:.3f} [{p[4]:.3f}, {p[5]:.3f}]" for p in old) or "none in the README table"
        chg = "; ".join((f"vs {p[0].split()[1]}: " + ("shrunk" if r["hi"] < p[4] else "grown" if r["lo"] > p[5] else "unchanged")) for p in old) or "-"
        P(f"| {cell} | {ad} / {jv} ({label}) | {r['n']} | {width:.3f} | {r['med']:.3f} [{r['lo']:.3f}, {r['hi']:.3f}] | {verdict} | {olds} | {chg} |")
    P("")
    P("Change = by interval overlap with the earlier build's interval (shrunk: the new interval lies wholly below, grown: wholly above, unchanged: they overlap).")
    P("")
    open(f"{HERE}/jvgap-official.md", "w").write("\n".join(md) + "\n")
    print(f"wrote {HERE}/jvgap-official.md; reproduction {len(ok)}/{len(checks)}; valid={valid}")


if __name__ == "__main__":
    main()

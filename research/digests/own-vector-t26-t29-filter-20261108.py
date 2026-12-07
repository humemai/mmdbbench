#!/usr/bin/env python3
"""own-vector-t26-t29-filter-20261108.py: scores rules T26 to T29 (filter pushdown) from the result rows; every number of the md comes from here.

Run:  uv run --no-project python -I own-vector-t26-t29-filter-20261108.py [--out FILE.md]     (prints markdown; writes only --out; starts nothing)
Reads: results/filter.jsonl (rows tagged own-vector-20261107-fix9, n=100000, cmd filter; the latest row per key), PREREGISTRATION.md (rule text quoted verbatim),
logs/filter-<ds>-report.md (only to cross-check the harness's own report against this recomputation). Own code: it does not import filter_report.py."""
import argparse
import json
import re
import subprocess
import sys

STUDY = "$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/own-vector-20261107"
RES = "$BUILD_SCRATCH/own-vector-20261107/results"
TAG, N = "own-vector-20261107-fix9", 100000
DS = ["sift128", "dbpedia768"]
CAP1 = "maxSegments=1,mergeFan=2,mergeRatePerSec=0"
# (label, index, ctor, kind)
ARMS = [("graph (live)", "graph", "", "graph"), ("graph (sealed)", "graph", "sealed=true", "graph"), ("tier default", "tier", "", "graph"),
        ("tier cap 1", "tier", CAP1, "graph"), ("flat exact", "flat", "quant=NONE", "exact"), ("ivf", "ivf", "", "ivf")]
LABEL = {(a[1], a[2]): a[0] for a in ARMS}
KIND = {a[0]: a[3] for a in ARMS}
GRAPH_ARMS = [a for a in ARMS if a[3] == "graph"]
PATTERNS = ("random", "range", "clustered")
SELS = (0.5, 0.1, 0.01, 0.001)
EFS = (50, 100, 200)
NPROBE = (16, 32, 64, 128)
# bars from the rules, copied from PREREGISTRATION.md
T26_EXACT, T26_FB_SHARE = 0.9995, 0.999
T27_DROP = 0.02
T28_RATIO, T28_SCAN_SHARE = 3.0, 0.5
T29_RECALL, NEAR = 0.95, 1.3
NOTE_SSTAR = {"sift128": 4000, "dbpedia768": 4900}  # the build-cost note's figures quoted in T28


def now():
    return subprocess.run(["date", "+%Y-%m-%d %H:%M KST"], capture_output=True, text=True, check=True).stdout.strip()


def prereg_line(prefix):
    hits = [ln for ln in open(f"{STUDY}/PREREGISTRATION.md", encoding="utf-8").read().splitlines() if ln.startswith(prefix)]
    assert len(hits) == 1, (prefix, len(hits))
    return hits[0][2:]


def load(ds):
    best = {}
    for line in open(f"{RES}/filter.jsonl", encoding="utf-8"):
        if not line.startswith("{"):
            continue
        r = json.loads(line)
        if r.get("cmd") != "filter" or r.get("harness") != TAG or r.get("dataset") != ds or r.get("n") != N:
            continue
        if r.get("recall10") is None or r.get("p50_us") is None or r.get("pattern") is None:
            continue
        k = (r["index"], r["ctor"], r["pattern"], round(float(r["sel"]), 6), int(r["sweep_val"]))
        if k not in best or r.get("ts", "") >= best[k].get("ts", ""):
            best[k] = r
    return best


def get(rows, arm, pat, sel, ef):
    return rows.get((arm[1], arm[2], pat, round(float(sel), 6), int(ef)))


def valid(label, r):
    """VOID rule: tier_failures not 0, or the segment count outside the arm's layout (cap 1: exactly 1; default: 1 to 8)."""
    if label.startswith("tier"):
        if r.get("tier_failures") != 0:
            return False
        seg = r.get("tier_segments")
        if seg is None:
            return False
        return seg == 1 if label == "tier cap 1" else 1 <= seg <= 8
    return True


def is_scan(label, r):
    k = KIND[label]
    if k == "exact":
        return True
    if k == "ivf":
        return False  # the rule has no class for a list probe; kept apart
    return (r.get("fallback_any_share") or 0.0) >= T28_SCAN_SHARE


def path(label, r):
    if r["pattern"] == "none":
        return "unfiltered"
    k = KIND[label]
    if k == "exact":
        return "scan"
    if k == "ivf":
        return "probe"
    fs = r.get("fallback_any_share")
    if fs is None:
        return "n/a"
    return "scan" if fs >= T28_SCAN_SHARE else "walk"


def fmt(x, d=1):
    return "n/a" if x is None else f"{x:.{d}f}"


def verdict_of(flags):
    return "VOID" if not flags else "HOLDS" if all(flags) else "FAILS"


def t26(rows):
    bad, flat_bad, fb_bad = [], [], []
    n_all = n_flat = n_fb = 0
    for (index, ctor, pat, sel, ef), r in sorted(rows.items(), key=lambda kv: str(kv[0])):
        label = LABEL.get((index, ctor))
        if label is None:
            continue
        n_all += 1
        if r.get("violations") or r.get("duplicates") or r.get("exceptions"):
            bad.append(f"{label} {pat} s={sel} ef={ef}: violations {r.get('violations')}, duplicates {r.get('duplicates')}, exceptions {r.get('exceptions')}")
        if pat == "none":
            continue
        if KIND[label] == "exact":
            n_flat += 1
            if r["recall10"] < T26_EXACT:
                flat_bad.append(f"{label} {pat} s={sel}: recall10 {r['recall10']:.4f}")
        elif label in ("graph (live)", "graph (sealed)") and (r.get("fallback_any_share") or 0.0) >= T26_FB_SHARE:
            n_fb += 1
            if r["recall10"] < T26_EXACT:
                fb_bad.append(f"{label} {pat} s={sel} ef={ef}: fallback_any_share {r['fallback_any_share']:.3f}, recall10 {r['recall10']:.4f}")
    lines = [f"- rows read (all six arms, every pattern including `none` and `all`): {n_all}; rows with a returned id outside the allowed set (`violations`), a duplicate id or an exception: {len(bad)}",
             f"- flat exact arm, filtered cells (every pattern except `none`) with recall10 at least {T26_EXACT}: {n_flat - len(flat_bad)} of {n_flat}",
             f"- graph (live) and graph (sealed) cells with `fallback_any_share` at least {T26_FB_SHARE} and recall10 at least {T26_EXACT}: {n_fb - len(fb_bad)} of {n_fb}"]
    lines += [f"  - {x}" for x in bad + flat_bad + fb_bad]
    return ("HOLDS" if n_all and not (bad or flat_bad or fb_bad) else "FAILS"), lines, n_all


def t27(rows):
    head = ["| arm | pattern | ef | unfiltered recall10 | s | filtered recall10 | drop | bar (drop at most) | verdict |", "|---|---|---|---|---|---|---|---|---|"]
    out, flags, void, failing = list(head), [], 0, []
    for arm in GRAPH_ARMS:
        for pat in PATTERNS:
            for ef in EFS:
                b = get(rows, arm, "none", 1.0, ef)
                for sel in (0.5, 0.1):
                    r = get(rows, arm, pat, sel, ef)
                    if b is None or r is None:
                        continue
                    drop = b["recall10"] - r["recall10"]
                    ok = valid(arm[0], b) and valid(arm[0], r)
                    holds = drop <= T27_DROP + 1e-12
                    if ok:
                        flags.append(holds)
                        if not holds:
                            failing.append((arm[0], pat, ef, sel, b["recall10"], r["recall10"], drop))
                    else:
                        void += 1
                    out.append(f"| {arm[0]} | {pat} | {ef} | {b['recall10']:.4f} | {sel} | {r['recall10']:.4f} | {drop:+.4f} | {T27_DROP} | {('HOLDS' if holds else 'FAILS') if ok else 'VOID'} |")
    return verdict_of(flags), out, flags, void, failing


def t27_low(rows):
    out = ["| arm | pattern | s | ef | path | recall10 | p50 us | flat exact p50 us, same cell | p50 over flat |", "|---|---|---|---|---|---|---|---|---|"]
    for arm in GRAPH_ARMS:
        for pat in PATTERNS:
            for sel in (0.01, 0.001):
                fl = get(rows, ("", "flat", "quant=NONE"), pat, sel, 0)
                for ef in EFS:
                    r = get(rows, arm, pat, sel, ef)
                    if r is None:
                        continue
                    out.append(f"| {arm[0]} | {pat} | {sel} | {ef} | {path(arm[0], r)}{'' if valid(arm[0], r) else ' (VOID row)'} | {r['recall10']:.4f} | {r['p50_us']:.1f} | {fmt(fl['p50_us'] if fl else None)} | "
                               f"{fmt(r['p50_us'] / fl['p50_us'] if fl else None, 2)} |")
    return out


def t28(rows, ds):
    out = ["| arm | pattern | ef | unfiltered p50 us | p50 us at s=0.01 | ratio | `fallback_any_share` | path | flat exact p50 us, same cell | verdict |", "|---|---|---|---|---|---|---|---|---|---|"]
    flags, void, failing = [], 0, []
    for arm in GRAPH_ARMS:
        for pat in PATTERNS:
            for ef in EFS:
                b, r = get(rows, arm, "none", 1.0, ef), get(rows, arm, pat, 0.01, ef)
                if b is None or r is None:
                    continue
                ratio = r["p50_us"] / b["p50_us"]
                scan = (r.get("fallback_any_share") or 0.0) >= T28_SCAN_SHARE
                holds = ratio <= T28_RATIO or scan
                ok = valid(arm[0], b) and valid(arm[0], r)
                fl = get(rows, ("", "flat", "quant=NONE"), pat, 0.01, 0)
                if ok:
                    flags.append(holds)
                    if not holds:
                        failing.append((arm[0], pat, ef, b["p50_us"], r["p50_us"], ratio, r.get("fallback_any_share")))
                else:
                    void += 1
                out.append(f"| {arm[0]} | {pat} | {ef} | {b['p50_us']:.1f} | {r['p50_us']:.1f} | {ratio:.2f} | {fmt(r.get('fallback_any_share'), 3)} | {path(arm[0], r)} | "
                           f"{fmt(fl['p50_us'] if (scan and fl) else None)} | {('HOLDS' if holds else 'FAILS') if ok else 'VOID'} |")
    be = []
    fl = get(rows, ("", "flat", "quant=NONE"), "none", 1.0, 0)
    if fl is None:
        be.append("- no flat exact unfiltered row: A* and s* cannot be computed")
    else:
        per = fl["p50_us"] * 1000.0 / N
        be.append(f"- flat exact unfiltered p50 {fl['p50_us']:.1f} us over n = {N}: {per:.1f} ns per id; the build-cost note's break-even for this dataset: about {NOTE_SSTAR[ds]} ids, s* about {NOTE_SSTAR[ds] / N:.3f}")
        be += ["", "| arm | ef | unfiltered p50 us | A* ids | s* |", "|---|---|---|---|---|"]
        for arm in GRAPH_ARMS:
            for ef in EFS:
                b = get(rows, arm, "none", 1.0, ef)
                if b is None:
                    continue
                a = b["p50_us"] * 1000.0 / per
                be.append(f"| {arm[0]} | {ef} | {b['p50_us']:.1f} | {a:.0f} | {a / N:.4f} |")
    return verdict_of(flags), out, flags, void, failing, be


def t29(rows):
    out = ["| pattern | s | best arm (valid, recall10 at least 0.95) | ef or nprobe | recall10 | p50 us | class | runner-up (other arm, p50 us) | within 1.3x |", "|---|---|---|---|---|---|---|---|---|"]
    cls = {p: {} for p in PATTERNS}
    near = []
    for pat in PATTERNS:
        for sel in SELS:
            cand = []
            for arm in ARMS:
                efs = (0,) if arm[3] == "exact" else NPROBE if arm[3] == "ivf" else EFS
                for ef in efs:
                    r = get(rows, arm, pat, sel, ef)
                    if r is None or r["recall10"] < T29_RECALL or not valid(arm[0], r):
                        continue
                    cand.append((r["p50_us"], arm[0], ef, r))
            cand.sort(key=lambda x: x[0])
            if not cand:
                cls[pat][sel] = "none"
                out.append(f"| {pat} | {sel} | none reaches {T29_RECALL} | | | | | | |")
                continue
            p50, label, ef, r = cand[0]
            other = next(((c[1], c[0]) for c in cand[1:] if c[1] != label), None)
            close = other is not None and other[1] / p50 <= NEAR
            if close:
                near.append(f"{pat} s={sel}: {label} {p50:.1f} us against {other[0]} {other[1]:.1f} us")
            c = "scan" if is_scan(label, r) else "probe" if KIND[label] == "ivf" else "walk"
            cls[pat][sel] = c
            out.append(f"| {pat} | {sel} | {label} | {ef} | {r['recall10']:.4f} | {p50:.1f} | {c} | {f'{other[0]}, {other[1]:.1f}' if other else ''} | {'yes' if close else 'no'} |")
    lines = []
    for pat in PATTERNS:
        sc = sorted(s for s, c in cls[pat].items() if c == "scan")
        wk = sorted(s for s, c in cls[pat].items() if c == "walk")
        pb = sorted(s for s, c in cls[pat].items() if c == "probe")
        above = [s for s in wk if sc and s > max(sc)]
        lines.append(f"- {pat}: best path is a scan at s in {sc if sc else 'none'}, a graph walk at s in {wk if wk else 'none'}, an IVF probe at s in {pb if pb else 'none'}; "
                     + (f"largest s with a scan best {max(sc)}, smallest s above it with a walk best {min(above)}" if sc and above else
                        f"largest s with a scan best {max(sc)}, no walk-best cell above it" if sc else "no cell where a scan is best"))
    return out, lines, near


def crosscheck(rows, ds, s26, s27, s28, flags27, flags28, n_void):
    """Compare the harness's own report with this recomputation: verdict words, VOID count, per-cell T27 and T28 verdicts."""
    p = f"{STUDY}/logs/filter-{ds}-report.md"
    txt = open(p, encoding="utf-8").read()
    h = {k: re.search(rf"### {k}[^\n]*: (\w+)\n", txt).group(1) for k in ("T26", "T27", "T28")}
    hv = int(re.search(r"VOID rows: (\d+)", txt).group(1))
    mine = {"T26": s26, "T27": s27, "T28": s28}
    lines = [f"- verdict words of `logs/filter-{ds}-report.md` against this script: " + "; ".join(f"{k} harness {h[k].upper()} / here {mine[k]}" for k in ("T26", "T27", "T28"))
             + f"; VOID rows harness {hv} / here {n_void}"]
    ok = all(h[k].upper() == mine[k] for k in h) and hv == n_void
    # per-cell T28 and T27 verdicts of the harness (its tables, parsed)
    sec28 = txt.split("### T28")[1].split("Break-even")[0]
    h28 = {}
    for ln in sec28.splitlines():
        c = [x.strip() for x in ln.strip().strip("|").split("|")]
        if len(c) == 9 and c[2] in ("50", "100", "200") and c[-1] in ("holds", "FAILS", "VOID"):
            h28[(c[0], c[1], int(c[2]))] = c[-1].upper()
    m28 = {}
    for arm in GRAPH_ARMS:
        for pat in PATTERNS:
            for ef in EFS:
                b, r = get(rows, arm, "none", 1.0, ef), get(rows, arm, pat, 0.01, ef)
                if b is None or r is None:
                    continue
                holds = r["p50_us"] / b["p50_us"] <= T28_RATIO or (r.get("fallback_any_share") or 0.0) >= T28_SCAN_SHARE
                m28[(arm[0], pat, ef)] = ("HOLDS" if holds else "FAILS") if valid(arm[0], b) and valid(arm[0], r) else "VOID"
    diff28 = [k for k in m28 if h28.get(k) != m28[k]]
    sec27 = txt.split("### T27")[1].split("Low selectivity")[0]
    h27 = {}
    for ln in sec27.splitlines():
        c = [x.strip() for x in ln.strip().strip("|").split("|")]
        if len(c) == 9 and c[2] in ("50", "100", "200") and c[-1] in ("holds", "FAILS", "VOID"):
            h27[(c[0], c[1], int(c[2]))] = c[-1].upper()
    m27 = {}
    for arm in GRAPH_ARMS:
        for pat in PATTERNS:
            for ef in EFS:
                b = get(rows, arm, "none", 1.0, ef)
                r5, r1 = get(rows, arm, pat, 0.5, ef), get(rows, arm, pat, 0.1, ef)
                if b is None or r5 is None or r1 is None:
                    continue
                holds = b["recall10"] - r5["recall10"] <= T27_DROP + 1e-12 and b["recall10"] - r1["recall10"] <= T27_DROP + 1e-12
                m27[(arm[0], pat, ef)] = ("HOLDS" if holds else "FAILS") if all(valid(arm[0], x) for x in (b, r5, r1)) else "VOID"
    diff27 = [k for k in m27 if h27.get(k) != m27[k]]
    lines.append(f"- T27 cells (arm x pattern x ef): harness table {len(h27)}, here {len(m27)}, cells with a different verdict {len(diff27)}")
    lines.append(f"- T28 cells (arm x pattern x ef): harness table {len(h28)}, here {len(m28)}, cells with a different verdict {len(diff28)}")
    ok = ok and not diff27 and not diff28 and len(h27) == len(m27) and len(h28) == len(m28)
    lines.append(f"- cross-check result: {'agrees on every item above' if ok else 'DISAGREES, see the differences listed above and read the rows'}")
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    a = ap.parse_args()
    o = []
    p = o.append
    p("# Own-vector filter pushdown: rules T26 to T29 scored mechanically (n=1 per cell)")
    p("")
    p(f"Generated {now()} by own-vector-t26-t29-filter-20261108.py from `results/filter.jsonl` (rows tagged {TAG}, n={N}, the latest row per key), with the rule text quoted from `PREREGISTRATION.md` "
      "and the harness's own `logs/filter-<ds>-report.md` used only as a cross-check. Read only, nothing typed. Runs: `ownvec-sift128-filter` and `ownvec-dbpedia768-filter` (finished, `.done` markers written). "
      "Every cell is n=1 (one process, one draw of each allow set): the figures are DESCRIPTIVE under DECISIONS #240 (5 or more runs per arm before any claim of 1.3 times or more), and nothing below is a finding beyond what each rule states.")
    p("")
    p("The pre-registration has no 'reading in advance' sentence for T26 to T29. The rule text is quoted verbatim next to each result instead; the harness's own 'What this does not show' text is in `logs/filter-<ds>-report.md`.")
    p("")
    p("Path classes used here: `scan` (flat arm always; graph and tier arms when `fallback_any_share` is at least 0.5, the T28 threshold), `walk` (graph and tier arms below it), `probe` (IVF, a list probe: the rules have no class for it).")
    p("")
    summary = []
    for ds in DS:
        rows = load(ds)
        n_rows = len(rows)
        void_rows = sum(1 for (i, c, *_), r in rows.items() if not valid(LABEL[(i, c)], r))
        p(f"## {ds}")
        p("")
        p(f"Rows read: {n_rows} (distinct keys of the six arms); VOID rows (tier_failures not 0 or segment count outside the layout): {void_rows}.")
        p("")
        s26, l26, _ = t26(rows)
        p(f"### T26 correctness: **{s26}**")
        p("")
        p("Rule: " + prereg_line("- T26 correctness."))
        p("")
        o.extend(l26)
        p("")
        s27, l27, f27, v27, bad27 = t27(rows)
        p(f"### T27 recall at s = 0.5 and 0.1 (graph, sealed, tier default, tier cap 1): **{s27}** ({sum(f27)} of {len(f27)} valid (arm, pattern, ef, s) cells hold; {v27} VOID; {len(bad27)} fail)")
        p("")
        p("Rule: " + prereg_line("- T27 recall."))
        p("")
        o.extend(l27)
        p("")
        p("Below s = 0.1 (no bar; path, recall10, p50 and the ratio to the flat exact scan in the same cell):")
        p("")
        o.extend(t27_low(rows))
        p("")
        s28, l28, f28, v28, bad28, be = t28(rows, ds)
        p(f"### T28 p50 at s = 0.01: **{s28}** ({sum(f28)} of {len(f28)} valid (arm, pattern, ef) cells hold; {v28} VOID; {len(bad28)} fail)")
        p("")
        p("Rule: " + prereg_line("- T28 latency."))
        p("")
        o.extend(l28)
        p("")
        p("Break-even (A* = unfiltered graph p50 divided by the flat exact p50 per id; s* = A* / n), computed from the rows:")
        p("")
        o.extend(be)
        p("")
        l29t, l29, near = t29(rows)
        p("### T29 the engine's thresholds: DESCRIPTIVE (no bar)")
        p("")
        p("Rule: " + prereg_line("- T29 the engine's thresholds."))
        p("")
        o.extend(l29t)
        p("")
        p("Per pattern, the classes of the best path (the engine plans a direct scoring of the allow-list at or below s = 0.2, and at or below 0.05 on the PQ path):")
        p("")
        o.extend(l29)
        p("")
        p("The rule names two classes (scan, walk). The IVF arm is a list probe and is its own class here (probe): where it is the best arm the cell is neither a scan nor a walk, so it is left out of the largest-s-with-a-scan and smallest-s-with-a-walk statements above. The harness report counted a probe cell as a walk; that difference is not scored.")
        p("")
        p("Cells where the best path and the runner-up are within 1.3 times (a claim in either direction needs repeats, DECISIONS #240): " + ("none" if not near else ""))
        p("")
        o.extend(f"- {x}" for x in near)
        p("")
        p("### Cross-check against the harness's own report")
        p("")
        o.extend(crosscheck(rows, ds, s26, s27, s28, f27, f28, void_rows))
        p("")
        summary.append((ds, s26, s27, s28, len(bad27), len(bad28), void_rows))
        if bad27:
            p(f"T27 failing cells, {ds}:")
            p("")
            p("| arm | pattern | ef | s | unfiltered recall10 | filtered recall10 | drop |")
            p("|---|---|---|---|---|---|---|")
            for arm, pat, ef, sel, b, r, d in bad27:
                p(f"| {arm} | {pat} | {ef} | {sel} | {b:.4f} | {r:.4f} | {d:+.4f} |")
            p("")
        if bad28:
            p(f"T28 failing cells, {ds} (ratio above {T28_RATIO} and `fallback_any_share` below {T28_SCAN_SHARE}):")
            p("")
            p("| arm | pattern | ef | unfiltered p50 us | p50 us at s=0.01 | ratio | `fallback_any_share` |")
            p("|---|---|---|---|---|---|---|")
            for arm, pat, ef, b, r, ratio, fs in bad28:
                p(f"| {arm} | {pat} | {ef} | {b:.1f} | {r:.1f} | {ratio:.2f} | {fmt(fs, 3)} |")
            p("")
    p("## Verdicts")
    p("")
    p("| dataset | T26 | T27 | T28 | T29 | T27 failing cells | T28 failing cells | VOID rows |")
    p("|---|---|---|---|---|---|---|---|")
    for ds, s26, s27, s28, b27, b28, v in summary:
        p(f"| {ds} | {s26} | {s27} | {s28} | descriptive | {b27} | {b28} | {v} |")
    p("")
    p("Rule (repetition): " + prereg_line("- Repetition."))
    p("")
    text = "\n".join(o) + "\n"
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(text)
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())

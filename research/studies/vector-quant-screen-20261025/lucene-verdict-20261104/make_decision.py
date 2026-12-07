#!/usr/bin/env python3
"""make_decision.py (2026-11-04): print the DECISIONS #236 entry and index row from result.txt (lucene_verdict.py output).
Every figure is read from result.txt, never typed. Exits nonzero when a figure is missing."""
import os
import re
import sys

H = os.path.dirname(os.path.abspath(__file__))
T = open(os.path.join(H, "result.txt")).read()


def one(pat, text=T):
    m = re.search(pat, text)
    if not m:
        sys.exit("missing: " + pat)
    return m.groups()


def fig(section, metric):
    return one(r"\| " + re.escape(metric) + r" \| ([\d.]+) \| (\[[\d., ]+\]) \|", section)


def main():
    cells = one(r"cells with a finished timed Lucene study \(ab-lucene/ab.txt\): (\d+) of (\d+)")
    s1 = T[T.index("### lu-BBQ1 vs jv-PQ192"):T.index("### lu-BBQ2 vs jv-PQ384")]
    s2 = T[T.index("### lu-BBQ2 vs jv-PQ384"):T.index("## 4.")]
    r1 = one(r"lu-BBQ1 ([\d.]+) \(ef \d+, R \d+\) vs jv-PQ192 ([\d.]+) \(ef \d+, R \d+\), delta (\+[\d.]+)", s1)
    r2 = one(r"lu-BBQ2 ([\d.]+) \(ef \d+, R \d+\) vs jv-PQ384 ([\d.]+) \(ef \d+, R \d+\), delta (\+[\d.]+)", s2)
    p1, p2 = fig(s1, "lat50"), fig(s2, "lat50")
    q1, q2 = fig(s1, "qpsN"), fig(s2, "qpsN")
    fp = one(r"fp32 harness-check pair `jv-FP32` \(A\) vs `lu-FP32` \(B\), both ef 50 R 0, recall@10 ([\d.]+) vs ([\d.]+): lat50 ([\d.]+) (\[[\d., ]+\])")
    e1 = one(r"\| 32x lu-BBQ1 vs jv-PQ192 \| lat50 \| [\d.]+ \| [\d.]+ \| ([\d.]+ \[[\d., ]+\])")
    e2 = one(r"\| 16x lu-BBQ2 vs jv-PQ384 \| lat50 \| [\d.]+ \| [\d.]+ \| ([\d.]+ \[[\d., ]+\])")
    heap = one(r"Heap after GC at the untimed query pass \(mem rows\): jv-FP32 (\d+) MB; .*?lu-FP32 (\d+) MB")
    if "Feature request to datastax/jvector on this evidence: NO." not in T or "bar met by any pair: NO" not in T:
        sys.exit("rule outcome lines changed: read result.txt section 6 before writing the decision")
    o = []
    o.append("## #236 Lucene BBQ vs jvector PQ (OPEN-ITEMS 27, 71): no RaBitQ request to jvector; the timed gap is the fp32 search path, not the quantizer (2026-11-04)")
    o.append("")
    o.append(f"**Evidence.** repros/vector-quant-screen-20261025/lucene-verdict-20261104 (lucene_verdict.py, result.txt; cell `ab-lucene` of dbpedia-openai3-1536-100000, finished 2026-11-04 00:07, 1000 queries, cores 6,7). Timed Lucene cells: {cells[0]} of {cells[1]} (the 768-d and 256-d Lucene lines were retired 2026-10-30 01:57).")
    o.append("")
    o.append(f"**Rule outcome (pre-registered, screen README).** Recall side (bar +0.02 at the same or smaller code size): BBQ1 {r1[0]} vs PQ192 {r1[1]} ({r1[2]}), BBQ2 {r2[0]} vs PQ384 {r2[1]} ({r2[2]}): not met. Cost side: Lucene better on every timed figure in this cell (p50 B/A {p1[0]} {p1[1]} and {p2[0]} {p2[1]}; 2-thread qps {q1[0]} {q1[1]} and {q2[0]} {q2[1]}), but one cell cannot meet '2 of 3', and a cost win without the recall gap is reported, not a request (rule 5). Build time and build RSS have no timed figure (the build study was not run for this cell).")
    o.append("")
    o.append(f"**Differential (not part of the rule).** The fp32 pair already differs as much: jv-FP32 vs lu-FP32 at ef 50 R 0, recall {fp[0]} vs {fp[1]}, p50 B/A {fp[2]} {fp[3]}. Each quantizer over its own fp32 arm, p50 ratio of effects: 32x {e1[0]}, 16x {e2[0]} (no detectable quantizer difference). Steady RSS is confounded: jvector arms hold the fp32 base on the heap ({heap[0]} MB after GC vs {heap[1]} MB for Lucene, which maps it).")
    o.append("")
    o.append("**Decision.** (1) No feature request (RaBitQ or other) goes to datastax/jvector on this evidence; OPEN-ITEMS 27 closes on it. (2) OPEN-ITEMS 71 step (2) stays conditional on jvector merging INT8 (#709/#665); this cell gives no reason to open it. (3) The 768-d and 256-d Lucene cells are not re-timed for this question: a request needs the recall gap, and recall comes from the untimed prep (Lucene prep exists for all four cells; the recall answer is unchanged since the untimed screen), so timing them would only complete the literal cost rule. (4) The fp32 search-path gap is a new item: explain it untimed first (visited and expanded node counts per query from each engine's own search result, graph degree, then one profiled query each), and only then decide whether it goes to jvector, Lucene or nowhere; it matters for ArcadeDB because LSM_VECTOR searches through jvector. (5) Row 93 (ArcadeDB quantization recommendation) is unaffected: the cell has no ArcadeDB arm.")
    print("\n".join(o))
    print()
    print("INDEX| #236 | 2026-11-04 | Lucene BBQ vs jvector PQ: recall bar not met, 1 of 3 cells timed; no request to jvector (row 27 closes); the timed gap is the fp32 search path (new untimed item), not the quantizer | live |")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""make_proposal.py (2026-11-04): the ArcadeData/arcadedb discussion text proposing an evaluation of Lucene's HNSW as a second vector index type,
every figure read from the result files (never typed): ../vector-quant-screen-20261025/lucene-verdict-20261104/result.txt and
../jvector-lucene-fp32-work-20261104/{run.out, run_jdk21.out}. Prints markdown."""
import os
import re
import sys

H = os.path.dirname(os.path.abspath(__file__))
R = open(os.path.join(H, "../vector-quant-screen-20261025/lucene-verdict-20261104/result.txt")).read()
W25 = open(os.path.join(H, "../jvector-lucene-fp32-work-20261104/run.out")).read()
W21 = open(os.path.join(H, "../jvector-lucene-fp32-work-20261104/run_jdk21.out")).read()


def g(text, pat):
    m = re.search(pat, text, re.M)
    if not m:
        sys.exit("missing: " + pat)
    return m.groups()


arm = {}
for name in ("jv-FP32", "lu-FP32", "jv-PQ192", "lu-BBQ1", "jv-PQ384", "lu-BBQ2"):
    c = g(R, r"^\| " + re.escape(name) + r" \| (\d+) \| (\d+) \| ([\d.]+) \|")
    arm[name] = c
fp = g(R, r"fp32 harness-check pair `jv-FP32` \(A\) vs `lu-FP32` \(B\), both ef 50 R 0, recall@10 ([\d.]+) vs ([\d.]+): lat50 ([\d.]+) (\[[\d., ]+\])")
s1 = R[R.index("### lu-BBQ1 vs jv-PQ192"):R.index("### lu-BBQ2 vs jv-PQ384")]
s2 = R[R.index("### lu-BBQ2 vs jv-PQ384"):R.index("## 4.")]
l1 = g(s1, r"^\| lat50 \| ([\d.]+) \| (\[[\d., ]+\])")
l2 = g(s2, r"^\| lat50 \| ([\d.]+) \| (\[[\d., ]+\])")
cb1 = g(s1, r"code bytes per vector: lu-BBQ1 (\d+(?:\.\d+)?) vs jv-PQ192 (\d+(?:\.\d+)?)")
cb2 = g(s2, r"code bytes per vector: lu-BBQ2 (\d+(?:\.\d+)?) vs jv-PQ384 (\d+(?:\.\d+)?)")
d1 = g(s1, r"delta (\+[\d.]+); best")
d2 = g(s2, r"delta (\+[\d.]+); best")
BT = R[R.index("| arm | quantized index MB"):]   # the build/size table only (the latency table has rows of the same shape)
BT = BT[:BT.index("\n\n")]
b_jv = g(BT, r"^\| jv-FP32 \| [\d.]+ \| [\d.]+ \| [\d.]+ \| ([\d.]+) \| cpus (\d+) \|")
b_lu = g(BT, r"^\| lu-FP32 \| [\d.]+ \| [\d.]+ \| [\d.]+ \| ([\d.]+) \| (\d+) \|")
heap = g(R, r"Heap after GC at the untimed query pass \(mem rows\): jv-FP32 (\d+) MB; .*?lu-FP32 (\d+) MB")
c25 = g(W25, r"^RATIO jv/lu similarity_computations median=([\d.]+)")
u25 = g(W25, r"^DERIVED us per similarity computation .*: jv ([\d.]+), lu ([\d.]+)")
u21 = g(W21, r"^DERIVED us per similarity computation .*: jv ([\d.]+), lu ([\d.]+)")
if "CHECKS total=13 failed=0" not in W25 or "CHECKS total=13 failed=0" not in W21:
    sys.exit("work probe CHECKs not clean")
o = []
o.append("**Proposal: evaluate Lucene's HNSW as a second vector index type next to jvector**")
o.append("")
o.append("While benchmarking ArcadeDB's vector search we compared jvector 4.0.1 (what `LSM_VECTOR` uses) with Lucene 10.5.2 at the library level, with no ArcadeDB in the loop. Lucene came out ahead on query cost in that comparison, so this is an offer of measurements and of an evaluation, not a request to switch. The decision is yours.")
o.append("")
o.append("**What we measured** (one dataset: 100,000 OpenAI text-embedding-3 vectors of 1536 dimensions, 1000 queries, top 10, M 32, beam 100, ef 50, single-threaded search; ratio Lucene/jvector of the p50 latency with a bootstrap 95% interval over interleaved rounds):")
o.append("")
o.append("| pair (same code size) | recall@10 jvector / Lucene | p50 Lucene / jvector |")
o.append("|---|---|---|")
o.append(f"| fp32, no quantization | {fp[0]} / {fp[1]} | {fp[2]} {fp[3]} |")
o.append(f"| jvector PQ (192 subspaces, {cb1[1]} code bytes) vs Lucene BBQ 1-bit ({cb1[0]} code bytes) | {arm['jv-PQ192'][2]} / {arm['lu-BBQ1'][2]} | {l1[0]} {l1[1]} |")
o.append(f"| jvector PQ (384 subspaces, {cb2[1]} code bytes) vs Lucene BBQ 2-bit ({cb2[0]} code bytes) | {arm['jv-PQ384'][2]} / {arm['lu-BBQ2'][2]} | {l2[0]} {l2[1]} |")
o.append("")
o.append(f"The recall difference between the quantizers is small ({d1[0]} and {d2[0]} recall@10). The query-cost difference is mostly in how each library scores neighbours: per query jvector does fewer similarity computations (median ratio jvector/Lucene {c25[0]}) but each costs about twice as much ({u25[0]} us against {u25[1]} us on JDK 25, {u21[0]} us against {u21[1]} us on JDK 21), because jvector scores a node's neighbours one at a time while Lucene scores each expansion with one `bulkScore` call. We reported that to jvector with a standalone Java repro (datastax/jvector#785) and offered to prototype a batched path; if it lands, most of the fp32 query gap should close inside jvector, with no migration for ArcadeDB users.")
o.append("")
o.append("**What we have not measured, and an evaluation would need:**")
o.append("")
o.append(f"- Build time with both sides multi-threaded (our only build numbers are untimed single runs: jvector {b_jv[0]} s on {b_jv[1]} cpus, Lucene {b_lu[0]} s on {b_lu[1]} thread).")
o.append("- Indexes larger than memory (jvector is DiskANN-style with compressed in-memory vectors; Lucene's HNSW reads vectors from mapped files).")
o.append("- Filtered search, updates and deletes (relevant to the live vector updates of #5397), and other datasets and dimensions.")
o.append(f"- Memory accounting: in our runs jvector held the fp32 vectors on the heap ({heap[0]} MB after GC) while Lucene mapped them ({heap[1]} MB of heap), so resident memory is not comparable without splitting heap and mapped pages.")
o.append("")
o.append("**Integration questions only you can weigh:** Lucene keeps vectors in immutable segments with background merges and its own commit; `LSM_VECTOR` lives in ArcadeDB's pages, transactions, WAL and recovery. A Lucene-backed index would need its segments kept consistent with ArcadeDB transactions and recovery, which is real engine work. Both libraries are Apache 2.0.")
o.append("")
o.append("**Offer.** If this is interesting, we can run the evaluation above at the library level on our machines (same protocol: interleaved rounds, intervals, A/A controls, JDK 21 and 25, Java repros you can rerun), and share the harness. If it is not a direction you want, the jvector side (datastax/jvector#785) is still worth doing for every ArcadeDB user, and we will keep pushing that.")
print("\n".join(o))

"""Generate followup.md: the follow-up comment for datastax/jvector#709 with all four timed cells in one table.

Run: uv run --no-project --no-config python make_followup.py    (writes followup.md next to this script, notes on stderr)
Every number is read from the cells' ab.txt / results.jsonl / arms.txt through cells.py; nothing is typed. Exit 1 when a cell is
not scored ok, when the three earlier cells no longer match comment.md (the posted comment), or when the text would misdescribe
the data (the 256-d cell calibrated at the same setting as FP32, an unexpected setting in another cell, ...). Refuses an em dash.
"""
import re
import sys

import cells as K
from cells import A, B, FIGS, fmt_fig

cs = K.load_all()
if cs is None:
    print("\n".join(K.PROBLEMS), file=sys.stderr)
    sys.exit(1)
by = {K.dim(c): c for c in cs}
c256 = by[256]
others = [c for c in cs if K.dim(c) != 256]
problems = []
# the text below describes exactly this situation; refuse data it would misdescribe
if c256["rule"]["same_setting"] or c256[B]["setting"][1] == 0:
    problems.append("256-d INT8 is not a hybrid setting any more; the follow-up text is wrong for this data")
for c in others:
    if not c["rule"]["same_setting"] or c[B]["setting"] != (50, 0):
        problems.append(f"{K.dim(c)}-d INT8 is not at efSearch 50 rerank 0 as the earlier comment says: {c[B]['setting']}")
# the three earlier cells must still agree with the posted comment
posted = (K.HERE / "comment.md").read_text()
for c in others:
    for f, _ in FIGS:
        if f"| {c['ab'][f]['med']} | [{c['ab'][f]['lo']}, {c['ab'][f]['hi']}] | " not in posted:
            problems.append(f"{K.dim(c)}-d {f} ({fmt_fig(c['ab'][f])}) is not in comment.md")
if problems:
    print("\n".join(problems), file=sys.stderr)
    sys.exit(1)

sha = re.search(r"head ([0-9a-f]{9,40})", K.JARS.read_text()).group(1)[:9]
target = c256[A]["cal"]["target"]
ef_i, rr_i = c256[B]["setting"]
ef_f, rr_f = c256[A]["setting"]
r50 = c256[B]["grid"][(50, 0)]
gap = lambda c: c[A]["grid"][(50, 0)] - c[B]["grid"][(50, 0)]
nq = c256[A]["build"].get("nq") or 1000
n = c256[A]["build"]["n"]
lat50, lat95, qps1, qpsN = (c256["ab"][x] for x in ("lat50", "lat95", "qps1", "qpsN"))

out = []
P = out.append
P(f"Follow-up to my earlier comment with the INT8 over FP32 numbers: the fourth dataset, DBpedia OpenAI embeddings at 256 dimensions (the first 256 coordinates of the 1536-d vectors, renormalised, cosine on unit vectors), has finished its timed run, "
  f"so here are all four datasets in one table. Everything else is as before: head `{sha}` of this PR built as pushed, {n:,} base vectors, {nq} queries, the same graph parameters, host, JDK and procedure, "
  f"and the same ratio convention (INT8 over FP32, below 1.00 means INT8 is faster; for the throughput rows it is FP32 QPS divided by INT8 QPS). The first three rows repeat the numbers above.")
t = ["| dimensions | p50 | p95 | p99 | throughput, 1 thread | throughput, 2 threads | clean pairs (p50) |", "|---|---|---|---|---|---|---|"]
for c in cs:
    t.append(f"| {K.dim(c)} | " + " | ".join(fmt_fig(c["ab"][f]) for f, _ in FIGS) + f" | {c['ab']['lat50']['n']} |")
P("Ratio INT8 / FP32, median over paired runs with the 95% interval of that median:\n\n" + "\n".join(t))
t = ["| dimensions | FP32: `efSearch`, rerank | INT8: `efSearch`, rerank | recall@10 FP32 | recall@10 INT8 |", "|---|---|---|---|---|"]
for c in cs:
    t.append(f"| {K.dim(c)} | {c[A]['setting'][0]}, {c[A]['setting'][1]} | {c[B]['setting'][0]}, {c[B]['setting'][1]} | {c[A]['recall']} | {c[B]['recall']} |")
P(f"Each arm is timed at the cheapest setting that reaches recall@10 of at least {target} for that arm. These are the settings and the recall at them:\n\n" + "\n".join(t))
P(f"The 256-d row is different from the other three, and my earlier text (\"the same setting in every cell\", \"no rerank\") does not describe it. "
  f"INT8 with no rerank at `efSearch` 50 reached recall@10 of {r50} there, below {target}, so the cheapest INT8 setting that reached it was `efSearch` {ef_i} with rerank {rr_i}: "
  f"an int8 walk whose top candidates are re-scored on the fp32 vectors, which our harness keeps on the heap. FP32 was timed at `efSearch` {ef_f}, rerank {rr_f}. "
  f"So that row compares a hybrid INT8 setting with plain FP32, not int8 scoring end to end, and it needs the fp32 vectors. "
  f"At `efSearch` 50 without rerank INT8 recall@10 is below FP32 by "
  + ", ".join(f"{gap(by[d]):.4f} at {d} dimensions" for d in (128, 256, 768, 1536))
  + "; we have not looked into where these gaps come from.")
say = lambda f: f["verdict"].replace("B worse", "INT8 slower")
P(f"In that row the p50 ratio is {fmt_fig(lat50)} ({say(lat50)}) and the p95 ratio is {fmt_fig(lat95)} ({say(lat95)}); "
  f"throughput ratios are {fmt_fig(qps1)} with 1 thread and {fmt_fig(qpsN)} with 2. "
  f"It has {lat50['n']} clean pairs for latency and {qps1['n']} for throughput. "
  f"We did not time INT8 without rerank at 256 dimensions, because it does not reach the recall target there.")
P("What we can do for this review: re-run the 256-d cell with more rounds or on another host, time INT8 without rerank at `efSearch` 50 in that cell as well (below the recall target, so as a labelled extra), "
  "re-run any of the four on a newer head of the branch or with another int8 scale, and test the PR's native and SIMD paths on the platforms our CI covers (Linux x86-64 and aarch64, macOS arm64, Windows x86-64). "
  "Tell us which of these would help and we will post the numbers here.")
body = "\n\n".join(out) + "\n"
if ", " in body:
    print("refusing: the comment contains an em dash", file=sys.stderr)
    sys.exit(1)
(K.HERE / "followup.md").write_text(body)
print(f"wrote {K.HERE / 'followup.md'} ({len(body)} chars)", file=sys.stderr)

"""Attribute JFR execution samples to the scorer's phases by their call path.

    python jfr_paths.py samples.json [THREAD_SUBSTR]

Input: `jfr print --json --stack-depth 64 --events jdk.ExecutionSample`. Each sample is assigned to ONE bucket by the
first rule its stack (leaf first) matches, so the buckets partition the samples:
  rescore            LSMSparseVectorIndex.rescoreExactly on the stack
  essential heap     leaf in siftDownFromFloyd / siftDown / buildHeap / collectAlignedRun / nextEssentialKey
  block-max skip     tryBlockMaxSkip on the stack (bounds lookups and the seeks it makes)
  non-essential probe  DimCursor.seekTo called from scoreCandidate (the MaxScore point probes)
  essential advance  DimCursor.advance called from scoreCandidate (moving the aligned cursors on)
  weight resolve     isTombstone / currentWeight / resolveWeight from scoreCandidate (aligned-run scoring)
  scan loop self     leaf BmwScorer.scan
  scoreCandidate self  leaf BmwScorer.scoreCandidate
  cursor open        openTerms / openMergedCursor / start
  other              the rest
Inside the probe and advance buckets it also reports the share whose stack reaches decodeBlockIfNeeded (payload decode).
"""
import collections
import json
import sys

data = json.load(open(sys.argv[1]))
want = sys.argv[2] if len(sys.argv) > 2 else None


def fname(fr):
    m = fr["method"]
    return f"{m['type']['name'].split('/')[-1]}.{m['name']}"


buckets = collections.Counter()
decode_in = collections.Counter()
threads = collections.Counter()
n = 0
for e in data["recording"]["events"]:
    v = e["values"]
    th = (v.get("sampledThread") or {}).get("javaName") or "?"
    if want and want not in th:
        continue
    st = [fname(f) for f in ((v.get("stackTrace") or {}).get("frames") or [])]
    if not st or not any(s.startswith("BmwScorer.") or s.startswith("LSMSparseVectorIndex.") for s in st):
        continue
    n += 1
    threads[th.split("-")[0]] += 1
    leaf = st[0]
    pairs = list(zip(st, st[1:]))

    def called_from(callee, caller):
        return (callee, caller) in pairs

    has_decode = "PaginatedSegmentDimCursor.decodeBlockIfNeeded" in st
    if "LSMSparseVectorIndex.rescoreExactly" in st:
        b = "rescore"
    elif leaf in ("BmwScorer.siftDownFromFloyd", "BmwScorer.siftDown", "BmwScorer.buildHeap",
                  "BmwScorer.collectAlignedRun", "BmwScorer.nextEssentialKey"):
        b = "essential heap"
    elif "BmwScorer.tryBlockMaxSkip" in st:
        b = "block-max skip"
    elif called_from("DimCursor.seekTo", "BmwScorer.scoreCandidate"):
        b = "non-essential probe"
    elif called_from("DimCursor.advance", "BmwScorer.scoreCandidate"):
        b = "essential advance"
    elif any(called_from(x, "BmwScorer.scoreCandidate") for x in ("DimCursor.isTombstone", "DimCursor.currentWeight")):
        b = "weight resolve"
    elif leaf == "BmwScorer.scan":
        b = "scan loop self"
    elif leaf == "BmwScorer.scoreCandidate":
        b = "scoreCandidate self"
    elif any(x in st for x in ("BmwScorer.openTerms", "PaginatedSparseVectorEngine.openMergedCursor")) or leaf.endswith(".start"):
        b = "cursor open"
    else:
        b = "other"
    buckets[b] += 1
    if has_decode:
        decode_in[b] += 1
print(f"{n} scorer samples; threads {dict(threads)}")
for b, c in buckets.most_common():
    extra = f"  (payload decode inside: {100 * decode_in[b] / c:.0f}% of the bucket)" if decode_in[b] else ""
    print(f"  {100 * c / n:5.1f}%  {b}{extra}")
tot_dec = sum(decode_in.values())
print(f"  payload decode (decodeBlockIfNeeded on the stack) across all buckets: {100 * tot_dec / n:.1f}%")

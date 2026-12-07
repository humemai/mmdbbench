# REMOVE WHEN: the dense tail diagnosis (dense-tail-20261021) is written up upstream or dropped.
# usage: jfr print --events jdk.ExecutionSample --stack-depth 64 f.jfr | python3 -I jfr_top.py [thread-substring]
# Prints sample count, top self frames, and inclusive share of fixed frame patterns (a sample counts once per pattern).
import collections, re, sys
thr = sys.argv[1] if len(sys.argv) > 1 else ""
samples, cur, inst, tname = [], None, False, ""
for l in sys.stdin:
    s = l.strip()
    if s.startswith("sampledThread"): tname = s
    if s.startswith("stackTrace = ["): cur, inst = [], True; continue
    if inst and s == "]":
        if (not thr or thr in tname) and cur: samples.append(cur)
        inst = False; continue
    if inst and s and s != "...": cur.append(re.sub(r"\s+line:.*$", "", s))
n = len(samples)
print("samples", n)
self_ = collections.Counter(c[0] for c in samples)
print("\nTOP SELF FRAMES")
for k, v in self_.most_common(25): print(f"{100*v/n:5.1f}%  {k}")
pats = ["LSMVectorIndex.findNeighborsFromVector", "GraphSearcher.search", "ArcadePageVectorValues.getVector", "VectorCache.get", "LocalDatabase.lookupByRID",
        "LocalBucket.getRecord", "BinarySerializer.deserialize", "PageManager.getImmutablePage", "PageManager.loadPage", "FileChannel", "ComponentFile", "readInternal",
        "ensureGraphAvailable", "loadPersistedGraph", "VectorUtil.", "SimdOps", "ArrayVectorFloat", "ResultSet", "SQLQueryEngine", "FunctionVectorNeighbors", "SelectExecutionPlanner",
        "OrderByStep", "G1", "Unsafe.copyMemory", "ForkJoinPool", "GraphIndexBuilder.addGraphNode", "ConcurrentNeighborMap", "NodeScoreIterator", "ScoreTracker", "AbstractGraphIndex",
        "evictOldestPages", "checkForPageDisposal", "TreeSet", "TreeMap", "PageManager.putPageInReadCache", "GraphBatch", "BuildScoreProvider", "ArcadePageVectorValues.forGraphBuild", "OnDiskGraphIndex", "ImmutableGraphIndex"]
print("\nINCLUSIVE SHARE (% of samples with the pattern anywhere in the stack)")
for p in pats:
    c = sum(1 for s in samples if any(p in f for f in s))
    if c: print(f"{100*c/n:5.1f}%  {p}")

# REMOVE WHEN: the #10254 PR is merged and verified. Writes pr-body.md from out/ab-*.txt and the #9391 Query1 run (numbers copied by the script).
import re, pathlib
H = pathlib.Path(__file__).resolve().parent
def p(f):
    t = (H / "out" / f).read_text()
    return {(int(n), k): float(v) for n, k, v in re.findall(r"RESULT n=(\d+) (\w+)\s+p50\s+([\d.]+) ms", t)}, set(re.findall(r"answer (\{.*\})", t))
rows = []
for j in ("25", "21"):
    (b, ab), (q, aq) = p(f"ab-base-{j}.txt"), p(f"ab-patch-{j}.txt")
    assert ab == aq, j
    for n in (1000, 2000, 4000, 8000):
        rows.append(f"| {j} | {n:,} | {b[(n, 'list')]:.2f} | {q[(n, 'list')]:.2f} | {b[(n, 'scalar')]:.2f} / {q[(n, 'scalar')]:.2f} |")
q1 = {a: re.search(rf"^{a} SINGLE Q1 p50_ms median-of-5-rounds=([\d.]+)", (H.parent / "discussion-9391-20261018/out-q1-patch.txt").read_text(), re.M).group(1) for a in ("base", "patch")}
log = (pathlib.Path.home() / "build-scratch/mvn-10254-cypher.summary").read_text().strip() if (pathlib.Path.home() / "build-scratch/mvn-10254-cypher.summary").exists() else "PENDING"
out = f"""Fixes #10254.

`GroupByAggregationStep` canonicalized, hashed and compared the grouping key element by element on every input row. A list kept next to an aggregate, as in `WITH r1, collect(DISTINCT b)`, is the same object on every row (the one list a `collect` upstream built), so the step cost the rows times the length of the list. Both paths now take the group of the row before when the key is the same object (`aggregateSingleKey`) or the key values are all the same objects (`aggregateMultiKey`), and fall back to the canonical lookup otherwise, so the groups themselves do not change: keys equal under `=` in different objects (`[1]` and `[1.0]`, #8561) still share a group, and keys that alternate keep their own.

`ListGroupingKey.java` from the issue, main `a2c54ef20f` with and without the patched class, embedded, p50 of 5 runs, 4 cores of a laptop (read the ratios); same answers in every cell:

| JDK | N | list key, before, ms | list key, after, ms | scalar key, before / after, ms |
|---|---|---|---|---|
""" + "\n".join(rows) + f"""

The list case is now as flat as the controls. On the query of Discussion #9391 (three such `WITH r1, r2, ..., collect(DISTINCT ...)` stages over about 10,000 vertices, a synthetic copy of its shape), Query1 goes from {q1['base']} ms to {q1['patch']} ms, p50, JDK 25, with the same answer.

Tests: `Issue10254ListGroupingKeyIdentityTest` (one group for one and two carried lists, equal lists in different objects, alternating keys, null keys, single and multi-key paths), plus the existing grouping tests (`OpenCypherGroupByTest`, `Issue6676NumericGroupByEqualityTest`, `Issue5789NumericDistinctEqualityTest`, `Issue5286AggregationOrderByGroupingKeyTest`, `Issue6629UnwindOptionalMatchAggregationScopeTest`, `CollectDistinctTest`, `Issue8335GAVOneHopAggregationTest`, `Issue9768CypherDottedAggregateTest`, `Issue6540DistinctKeyDelimiterCollisionTest`, `CypherCaseWrappedAggregationIssue5220Test`, `Issue10008ParallelLightEdgeValueOpsTest`): 213 tests, 0 failures. The whole `com.arcadedb.query.opencypher` test package: {log}.
"""
(H / "pr-body.md").write_text(out); print(out)

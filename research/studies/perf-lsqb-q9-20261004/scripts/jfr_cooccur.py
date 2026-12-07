#!/usr/bin/env python3
"""jfr_cooccur.py PRINT.txt: for the query thread ("main") of a `jfr print --stack-depth 64` text dump, the share of
samples whose stack holds each frame below, and the share that holds checkRelationshipExists together with each of
the two filters that call it (the parse is jfr_top.py's)."""
import re
import sys

samples, cur, thread = [], None, None
for line in open(sys.argv[1]):
    s = line.strip()
    if s.startswith("jdk.ExecutionSample"):
        cur, thread = [], None
    elif s.startswith("sampledThread"):
        thread = s
    elif cur is not None and s == "}":
        samples.append((thread, cur))
        cur = None
    elif cur is not None and ("line:" in s or s.endswith(")")) and not s.startswith(("startTime", "state", "sampledThread")):
        m = re.match(r"(.*?)\(", s)
        if m:
            cur.append(m.group(1))
main = [set(st) for th, st in samples if th and '"main"' in th]
tot = len(main)
P = "com.arcadedb.query.opencypher.ast.PatternPredicateExpression.checkRelationshipExists"
FO = "com.arcadedb.query.opencypher.executor.operators.FilterOperator$1.fetchMore"
FP = "com.arcadedb.query.opencypher.executor.steps.FilterPropertiesStep.evaluateCondition"
pct = lambda n: f"{100 * n / tot:.1f}%"  # noqa: E731
print(f"samples on main {tot}")
for fr in (P, FO, FP, "com.arcadedb.graph.EdgeIteratorFilter.hasNext", "com.arcadedb.database.LocalDatabase.lookupByRID",
           "com.arcadedb.graph.ImmutableEdge.checkForLazyLoading", "com.arcadedb.graph.MutableEdgeSegment.nextEntryInBuckets"):
    print(f"{pct(sum(fr in st for st in main)):>7}  {fr}")
print(f"{pct(sum(P in st and FO in st for st in main)):>7}  checkRelationshipExists under FilterOperator$1.fetchMore")
print(f"{pct(sum(P in st and FP in st for st in main)):>7}  checkRelationshipExists under FilterPropertiesStep.evaluateCondition")
print(f"{pct(sum(P in st and FO in st and FP in st for st in main)):>7}  under both")

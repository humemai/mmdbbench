"""classify.py: rules (regular expression on the compared file name -> class, reason) for the differences compare_sweep.py reports. A difference matching no rule is UNEXPLAINED.
Classes: noise (run-to-run variation of a time, rate, count bounded by time, id, timestamp, log line or stack-trace line number), intended (the upstream commit / PR says so), known (equal on both builds, see the earlier drafts)."""
import re
RULES = [
 (r"^(agg-parallel|close-per-index|ddl-race|hunt-parser-20261003/MultiSelectorScaling|repros-root/CypherPointLookupParams|traverse-cost|verify-9218-20261005/(DmlPlan|SqlIndexStats)|hop3-cypher|shipdate-index|rid-lookup-scaling/LockStress|verify-9219-9223-20261005/Sparse|sql-aggregation-overhead)", "noise", "timings, rates, core counts and counts of operations done in a fixed time"),
 (r"^(backup-diff/BackupDiff|pg-dollar-param|wal-flush-scope|gav-per-edge|lsqb-q4q7|repros-root/(DtNullRepro|TsLastPointVsDocument)|hunt-plugins-20261003/MongoBsonTypesDropped)", "noise", "timestamps, file ids, temp paths, client ids, build timestamps"),
 (r"^hunt-parser-20261003/PlannerRaw", "noise", "stack-trace line numbers of SelectExecutionPlanner moved by two lines"),
 (r"^(hunt-crash-20261003/VectorMissingAfterConcurrentLoad|ts-diff/)", "noise", "number of records / samples loaded by a time-bounded writer"),
 (r"^vector-diff/", "noise", "HNSW recall and a SEVER line from a graph build racing a close: nondeterministic, see out/rerun (3 runs per arm)"),
 (r"^limit-interrupt-close/", "noise", "log lines of interrupted parallel scans (counts differ per run)"),
 (r"^targeted/LiteralShapeDiff", "noise", "the header line states that the setting exists on N and not on O; all ANS digests equal"),
 (r"^rerun/VectorDiff", "noise", "3 reruns per arm of the ef100 case: the SEVER line and recall 0.991 or 0.995 occur on both builds"),
 (r"^rid-lookup-scaling/RidLookupScaling", "noise", "lookup rates (N ran on cores 14-15, O on 6-7) and exit 137 on O JDK 21 against exit 0 on N"),
 (r"^equality-consistency|^unidirectional", "noise", "timings"),
 (r"^hunt-schema-20261003/CreatePropertyTypeCheck.*stderr", "noise", "stack-trace line number of DocumentValidator.throwValidationException moved (#9808 adds code above it)"),
 (r"^fresh-hunt/Bg2Pow53", "intended", "#9710/#9719 (c42fd1098b, 9c82a9197e) and #9718/#9720 (a2abc0eb0a): min/max/sum of a LONG past 2^53 answer the stored longs; the previous sweep's draft (Double, rounded) is fixed in N"),
 (r"^fresh-hunt/CountDuringCompaction", "intended", "#9716/#9746 (7e0b9787ed): both layers counted in one compaction read-lock window; N shows 0 queries above, 0 went down"),
 (r"^fresh-hunt/TsFresh", "intended", "#9721 (a2abc0eb0a): an absent integral sample is null, not 0 (the oracle's model holds 0); TsFresh9721 (null written as 0) has 0 BAD on N in matrix, big, conc, edge, empty (list-h)"),
 (r"^fresh-hunt/GavFresh", "better-unexplained", "N has 10 BAD of 266 checks, O 19 of 267: the 9 'din differs after reopen' lines are gone, the other 10 BAD lines are the same on both builds; no commit text names it"),
 (r"^gav-lifecycle/GavAsyncReopen", "intended", "#9738/#9761 (12914eb5aa): the fused chain plan now reads 'fused count(*) AS n' and has no AGGREGATION step"),
 (r"^hunt-bindings-engine-20261003/ByteArrayInListToJson", "intended", "e4b7c19981 (#9810): Result.valueToJSON recurses into a Map like the Iterable arm, so a byte[] in a map is base64 like at top level and in a list (targeted-i/JsonNested)"),
 (r"^hunt-mongo2-20261004/AlgoAstarWeight", "intended-side-effect", "e4b7c19981 (#9810): same Map recursion; nodes and relationships of a path inside a map render as RIDs, as they already did inside a list and at top level (targeted-i/JsonNested); the commit text does not mention this consequence"),
 (r"^index-scan-matrix/", "intended", "Cypher string-versus-number equality now matches SQL (the SQL!=CYPHER lines are gone; #9794 and #9695 declared text form), also IssueCases lines"),
 (r"^rerun/VectorMissing", "noise", "number of records loaded by a time-bounded writer (and commits); own-vector misses 0 in every run"),
 (r"^cypher-writes/CypherWrites\.api-grow\.base-21\.stderr", "noise", "a SEVER line (page flush after close) occurs on O only, in one of the runs: a close race"),
 (r"^verify-batch3-20261004/Extra9065\..*stderr", "log-only", "the MongoDB wire library no longer logs a SEVER stack for count on a missing collection; the client still gets error 26 and every answer is equal"),
 (r"^hunt-gremlin-20261004/Repro7b", "intended", "#9781 (c1d9b348c5): nested Gremlin maps are named like the row, T.id as @rid and T.label as @type (elementMap IN/OUT over HTTP)"),
 (r"^backup-diff/ExportGaps", "better", "#10201 (b4c8be04e9, PR #10253): JSONL export writes a type tree ('y') for undeclared values, so an undeclared NaN or Infinity comes back a Double, not a String (the 5 WRONG lines are ok on N)"),
 (r"^gav-lifecycle/Gav(Lifecycle|PlanCache)", "intended", "#10212 (4fc3a75d65, fixes our #10189): ASYNCHRONOUS merges commits instead of rebuilding, so the status after a write reads STALE, the CSR is not rewritten after a reopen and the CSRBuilder sampling warnings of the rebuild are gone; every answer ok on both builds"),
 (r"^targeted/CypherAbsenceDiff\.base-\d+\.stderr", "log-only", "N logs CSRBuilder property-sampling warnings for its views; the stdout (answers) is SAME"),
 (r"^verify-9158-20261004/CypherNestSoe", "intended", "a quantified path pattern nested in another now parses (was FeatureNotImplemented)"),
 (r"^verify-9219-9223-20261005/Null(Adjacent|Args)", "noise", "SQLFunctionVectorNeighbors line number moved by one; math_abs/sqrt/max no longer log a SEVER stack for a null argument"),
 (r"^(targeted-i|ts-upgrade|ts-fresh-9721|rerun/(IndexVsScan|Grouped|TsFresh|RidLookup))", "new-program", "follow-up and list-h / chain-i programs, read by make_summary.py sections, not as output compares"),
 (r"^targeted-g/", "new-program", "list-g programs, O against N by targeted_summary.py, not a compare of outputs"),
]
def classify(name):
    for rx, cls, why in RULES:
        if re.search(rx, name): return cls, why
    return None, None

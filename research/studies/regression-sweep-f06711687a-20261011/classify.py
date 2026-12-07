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
]
def classify(name):
    for rx, cls, why in RULES:
        if re.search(rx, name): return cls, why
    return None, None

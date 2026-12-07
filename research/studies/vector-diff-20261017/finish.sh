#!/usr/bin/env bash
# finish.sh : writes out/summary.txt from the run outputs (numbers come only from summarize.py reading out/*.txt)
D=$(cd "$(dirname "$0")" && pwd)
{
cat <<'HDR'
Vector search differential, 2026-10-17. Program: VectorDiff.java (one file, source launcher). Runner: run.sh (docker, cores 6-7, -m 4g, -Xmx2g, jars at /alib).
Builds: main a759246daa (26.11.1-SNAPSHOT) = tags m25 (JDK 25) and m21 (JDK 21); release 26.10.2 = tags r25 and r21.
Each run: a type V (id, cat 0-19, num 0-99, emb), LSM_VECTOR index, 30 seeded queries, exact brute force in Java over the model of live records.
Phases: load, 5 more insert batches, plant records at the queries, vector updates, category updates, deletes, reinsert same id, SQL set-based delete and SQL literal updates and three updates of one record in one transaction, async insert, async update, async delete, an open transaction with all kinds then rollback, reopen, COMPACT INDEX, mutate again, reopen, REBUILD INDEX.
Checks per phase: plain k=10/100, k above the live count, maxDistance (rank 15, below nearest, with filter, and equal to the plain k=50 result cut at the radius), filter as RID list and as subquery (cat, cat+num, 3 random RIDs, live plus deleted RIDs), rerank over a filtered SELECT and over filtered neighbors, groupBy with and without filter, fuse RRF structure, query by id-string key.
Counters: short (fewer rows than min(k, matching live)), dup, dead (deleted record returned), filterFail (record outside the filter), distOff (reported distance differs from the distance to the record's CURRENT vector), unsorted, overMax, extra (more than k), unknown RID, threw. top1miss and recall are shown but never mark BAD.
Shapes (full matrix m25): d8 n2000 document; d32 n10000 4 buckets storeVectorsInGraph document; d64 n20000 vertex. Short matrices (m21, r25, r21): d8 and d64 shapes.
Edge section per run (and edge-* runs, N=0): empty type, k 0/-1/huge, UPDATE emb null/REMOVE, DELETE, wrong-dimension insert and update, query vector wrong dimension/NaN/Infinity/zero, 18 filter argument forms, RID of another type, maxDistance forms, identical vectors, DELETE FROM and TRUNCATE then reinsert, efSearch variants, vector.fuse RRF/LINEAR/DBSF against a numeric oracle, bad vectors present when the index is created.
How to read BAD: "maxDistance=rank15 k=50" short is recall (the consistency check "maxDistance == plain k=50 cut" is ok in every phase); "filter param: Set<RID>/String[]/RID[]" is a loud rejection (must be a list), informational.
HDR
echo
python3 -I "$D/summarize.py" "$D/out"
echo
echo "== edge-only runs (edge-*.txt): EDGE BAD lines"
grep -H "^EDGE BAD" "$D"/out/edge-*.txt 2>/dev/null | sed "s|$D/out/||" | cut -c1-260 || true
echo "edge-only files: $(ls "$D"/out/edge-*.txt 2>/dev/null | wc -l)"
} > "$D/out/summary.txt"
echo wrote "$D/out/summary.txt"

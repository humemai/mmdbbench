REMOVE WHEN: the #9391 probe is filed or closed.

# Discussion #9391 probe (synthetic data, Query1, 8 cores)

Verdict: LEAD (perf, not a lock). Query1's CPU is mostly the engine re-keying huge constant lists once per row in GroupByAggregationStep. See below.

Data: asset_info_master 10,000 (90% TABLE), role_master 40, role_group_master 30, public_asset 1,000, lineage_edge 26,950. Query1 returns 5,004 rows. Prog.java, run.sh, matrix.sh here; raw output in results/.

## RESULT (row count + hash identical in all 8 configs: rows=5004 hash=4eb5d4e1f063)

| JDK | build | index | Q1 p50 ms (median of 5 rounds, min-max) | qps 1T | 2T | 4T | 8T | 8T/1T |
|--|--|--|--|--|--|--|--|--|
| 21 | main 5fbf2c0ff8 | noidx | 304.04 (302.93-310.09) | 3.40 (3.40-3.60) | 6.60 (6.40-6.80) | 10.20 (9.20-10.40) | 13.99 (13.19-14.40) | 4.12 |
| 21 | main 5fbf2c0ff8 | idx | 289.12 (288.16-346.70) | 3.60 (3.60-3.80) | 6.40 (6.20-6.80) | 10.40 (9.96-10.40) | 13.80 (13.00-14.20) | 3.83 |
| 21 | 26.10.2 | noidx | 305.46 (303.15-325.91) | 3.20 (3.00-3.40) | 5.60 (5.58-5.60) | 9.60 (9.60-9.79) | 12.59 (12.00-13.20) | 3.94 |
| 21 | 26.10.2 | idx | 325.28 (317.97-334.30) | 3.20 (3.20-3.40) | 5.60 (5.40-6.00) | 9.60 (9.58-9.80) | 12.58 (12.00-13.80) | 3.93 |
| 25 | main 5fbf2c0ff8 | noidx | 252.24 (249.42-257.39) | 4.00 (3.80-4.00) | 7.60 (7.20-7.60) | 11.39 (11.00-12.00) | 15.54 (15.00-16.00) | 3.88 |
| 25 | main 5fbf2c0ff8 | idx | 258.48 (255.90-264.82) | 4.00 (3.80-4.00) | 7.80 (7.60-8.00) | 12.60 (11.80-13.00) | 16.20 (15.54-16.60) | 4.05 |
| 25 | 26.10.2 | noidx | 280.33 (278.46-281.55) | 3.80 (3.80-4.00) | 6.80 (6.00-6.80) | 11.20 (10.57-11.40) | 15.60 (14.97-16.00) | 4.11 |
| 25 | 26.10.2 | idx | 269.63 (260.00-273.40) | 3.80 (3.80-4.00) | 7.60 (7.20-7.60) | 11.20 (11.00-12.20) | 15.28 (15.00-16.00) | 4.02 |

Laptop numbers are ratios only. Each qps cell is the median of 5 runs of 5 s (min-max). Q1 p50 is 5 rounds x 5 queries after 15 warm-ups. The update (U1, SQL on a 300-doc type) p50 was 0.5-0.6 ms, not an issue.

## Plan of Query1 (EXPLAIN, identical in both builds)

Traditional (non-optimized) executor, reason `Query pattern not yet supported by optimizer`. Stages: MATCH a1 -> AGGREGATION COLLECT(a1) -> OPTIONAL MATCH a2 -> GROUP BY [r1] COLLECT(DISTINCT a2) -> OPTIONAL MATCH a3 -> GROUP BY [r1,r2] COLLECT(DISTINCT a3) -> OPTIONAL MATCH p -> OPTIONAL MATCH a4 -> GROUP BY [r1,r2,r3] COLLECT(DISTINCT a4) -> UNWIND -> WITH DISTINCT -> OPTIONAL MATCH v -> GROUP BY [n] -> n{.*} -> ORDER BY -> RETURN.
PROFILE with indexes: a1/role/role_group/public_asset/a4 matches all use their index (`[index: asset_info_master[_key]]`, 1,000 rows in 636us). Without indexes, a4 is ONE scan of 10,999 rows (4.7 ms), not one per public asset. So the user's suspected full-scan-per-outer-row does NOT happen; idx vs noidx differ by < 10% (table above). (Only the main build was PROFILEd: check-main25-*.txt.)
PROFILE time per stage (idx): GROUP BY [r1] COLLECT(DISTINCT a2) 19.1 ms, GROUP BY [r1,r2] COLLECT(DISTINCT a3) 70.0 ms, GROUP BY [r1,r2,r3] COLLECT(DISTINCT a4) 55.1 ms (total 381 ms under PROFILE). The three list-keyed GROUP BY stages are ~145 of 381 ms; the node matches are < 1 ms.

## Top JFR frames (1 thread, idx, main/JDK25, 3,661 samples in the timed loop; jfr-idx-1thread-main25.txt)

- 32.3% self com.arcadedb.function.DistinctNumericKey.canonicalize (40.3% inclusive); 1,441 of its sampled stacks come via GroupKeyValues.<init> <- GroupByAggregationStep.evaluateGroupingKey <- aggregateMultiKey, 180 via aggregateSingleKey
- 12.0% HashMap$TreeNode.getTreeNode, 7.7% RID.hashCode, 6.2% RID.equals, 3.8% ArrayList.hashCodeRange, 4.4% HashMap.putVal (hashing/equals of the same big lists)
- 5.0% BinarySerializer.deserializeValue (real record reads), MapProjection `n{.*}` 6.2%, OrderBy 7.4%

Cause (engine/.../GroupByAggregationStep.java:246): every input row of a `WITH r1, r2, COLLECT(DISTINCT x)` canonicalizes the grouping key, a list of 341 / ~4,400 / ~6,000 vertices that is the SAME for all rows. Each row walks, hashes and equals the whole list: cost = rows x list size (about 4,080 x 341, 1,818 x 4,400, 1,000 x 6,000 element visits), quadratic in data size.

## Control (results/control-25-*-idx.txt): same answer, 4 UNION branches instead of the collect chain

Head of Q1 (through `WITH DISTINCT n`) p50 170.65 ms (min-max 167.09-173.52) on main, 162.56 (161.93-164.02) on 26.10.2. The same set via UNION p50 10.91 ms (10.84-11.98) / 11.03 (10.71-11.67). Both return rows=5095 hash=8a147d6372b4. Ratio about 15.6x (main), 14.7x (26.10.2). The head alone is ~66% of Q1 (258 ms).

## Scaling (table above)

8 threads give 3.83-4.12x of 1 thread in all 8 configs (< 4.5x). JFR at 8 threads (30 s, main/JDK25, 6,227 samples; jfr-idx-8thread-main25.txt): jdk.JavaMonitorEnter 0 events, jdk.ThreadPark 38 events, all PageManagerFlushThread idle polling. Same hot frames (canonicalize 30.9%, HashMap$TreeNode.find 10.5%, RID.hashCode 8.9%, RID.equals 7.5%). No contended lock or shared hot path: the shortfall looks like allocation/cache-bound pointer chasing plus a hybrid CPU (Core Ultra X9; cpuset 4-11 may mix core types). I do not claim a concurrency bug.

## Verdict: LEAD

Frame: GroupByAggregationStep.aggregateMultiKey/evaluateGroupingKey -> GroupKeyValues.<init> -> DistinctNumericKey.canonicalize (+ RID.hashCode/equals/tree-bin in the group HashMap). Roughly half of Q1 CPU (canonicalize 40% inclusive plus hash/equals ~20%, overlapping). The collect chain costs ~15x the equivalent UNION. Possible fix (nothing filed or posted): skip re-keying when the key is constant across the stage's input, or cache the canonical key/hash per list instance. Indexes do not help; the user's guessed cause (scan per public asset) is not the cause. On their real 3K-row data the factor should be similar since cost is rows x list length.

Not run: a size sweep of the quadratic growth, and a CALL{} rewrite of the tail. `gh search` found no existing issue on list grouping keys (#9404/#9518 are the OOM, fixed by #9433/#9528). gh calls used: 6.

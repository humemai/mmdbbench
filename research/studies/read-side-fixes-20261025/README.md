# read-side-fixes-20261025: B-01 (find_nearest), N-09 (RID parameter), P-02 (record id type)

Written 2026-10-25 17:52 KST. REMOVE WHEN: PRs #529-#534 and ArcadeData/arcadedb-python #49 and #51 are merged or closed and the rows B-01, N-09, P-02 of BACKLOG-bindings.md are moved to DECISIONS.md. Nothing here was timed; every number is an untimed count from the named test or probe. Nothing was merged. No image rebuild was used (all three rows were Python plus one bridge-jar class).

## PRs (all draft)

| row | PR | base | note |
|---|---|---|---|
| B-01 JVM | humemai #534 | main | `GraphCalls.topHits`: merge the bucket hit lists by score (stable), load only the final k. Port: ArcadeData/arcadedb-python #51 |
| B-01 native | humemai #533 | perf/native-find-nearest-ndarray (#523) | stacked on #523 (real conflict in `_native/schema_objects.py`); retarget to native-preview after #523 merges. Lazy vector, see below |
| N-09 | humemai #529 | native-preview | RID as a parameter. Trivial conflicts: #514 (import line in `_native/database.py`), #522 and #533 (`tests/conftest.py` collect_ignore line) |
| P-02 JVM | humemai #530 | main | tests and docs only (JVM wheel unchanged). Port: ArcadeData/arcadedb-python #49 |
| P-02 native | humemai #531 | native-preview | native `RID` surface and `Result.get_rid()` on a projected `@rid`. Clean against #514, #521, #522, #525, #526 |

## B-01

- JVM: B buckets = B vector indexes; the old path did `GraphCalls.hits` (record lookup plus wrapper) for every hit of every bucket, then sorted and kept k. Now `topHits` merges first. Counted by the new tests at B=4, k=10: wraps and lookups 40 -> 10. B=1 is unchanged by construction (every hit is a final hit): the 1077 us of record lookups and wrappers in jpype-crossings-20261022 section 1 is NOT touched by this change; the gain is for B>1 and is unmeasured (a timed study is a separate step). Result identity: probes/fn_dump.py (fixed seed, 600 x 16-d, 4 buckets, k=1,5,10,50, 30 queries each, 121 keys incl. the hit shape) on origin/main (jvm_base_b4) and on the branch (jvm_new_b4) is identical. sha256 (first 16): 0d719238fa0c1b13  jvm_base_b4.json;0d719238fa0c1b13  jvm_new_b4.json;91cc1e77ef36fe3f  nat_base_b4.json;
- One edge differs on purpose: a missing record raises only if it is among the final k.
- native: `vectorNeighbors` already merges the buckets inside the engine, so there is nothing to merge in Python; the cost there is the payload. The old statement `SELECT expand(vectorNeighbors(...))` shipped each hit's record TWICE (nested `record` and flattened into the row), the vector both times: 2570 floats for k=10 at dim 128 (untimed count). Now `SELECT *, !<vector>, !record FROM (SELECT expand(vectorNeighbors(...)))`: 10 floats (the distances). The documented hit is a full record (docs/api/vector.md), so the vector is lazy: the first access to it (or to_dict, get_property_names, has_property of it, modify, save, set) costs one lookup_by_rid (0 lookups for a search that reads only other properties, 10 for 10 hits whose vectors are all read). Probe results of the SQL variants: probes/sql_variants*.py (`record.exclude(?)` returns None for a type with a property called record, so it was not used; `record.@type` is valid SQL, `@cat` is not an SQL attribute). Found on the way: on unchanged native a type with a property named record made find_nearest raise AttributeError; the new SQL fixes it (test in #533).
- Native identity: nat_base_b4 dump identical before and after at 1, 4 and 8 buckets.

## N-09

- Statement cache keyed by text: CONFIRMED, upstream ArcadeData/arcadedb main at 26f0bf889b. `SegmentedLRUCache<String, Lookup>` keyed by the statement text (engine/.../query/literal/LiteralParameterizer.java:65, :134), size `arcadedb.sqlStatementCache` default 300 (GlobalConfiguration.java:765). The literal extraction only takes integer, floating-point and non-empty string tokens (SQLLiteralParameterizer.java:112, isCandidate) and keeps every literal in a FROM target, so `SELECT FROM #1:0` and `SELECT FROM #1:1` are two entries. The native path ends in the same `SQLQueryEngine.parseParameterized` (ArcadeNative.java:258-262, SQLQueryEngine.java:285).
- Untimed counts (25 records, tests/test_native_statement_texts.py): lookup_by_rid 25 distinct texts -> 1; get_out_edges / get_in_edges / get_both_edges 72 calls -> 3 texts; Edge.get_in / get_out 48 calls -> 2; save, delete 1 each; new_edge 2 per label. Only lookup_by_rid and new_edge were measured before the change; the other before-figures follow from the code.

## P-02

- Decision: a record id inside a row (SELECT @rid, a LINK property, a list of links, get_identity()) is an RID OBJECT on both wheels, str() is the text; get_rid() is text on both. The backlog row ("text on the JVM wheel") was wrong: the JVM wheel returns a JPype `DatabaseRID` for every row value (probes/rid_probe.py); the digest in native-columnar-results-20261025 compared text. Why object: docs/api/results.md already says RIDs in rows come over "as the engine's own object" and record-wrappers.md says get_identity() is the RID object and a string comes from get_rid() or str(); making the JVM wheel return text would break rid.getBucketId() and passing the value back; the JVM wheel has the users. Native gets the Java-named read surface (getBucketId, getPosition, toString, isValid, equals, compareTo, ordering). `rid == "#10:5"` is not part of the contract (False on JVM, True on native); the docs say compare str(rid).
- Side finding: a lone list as the only extra argument of query() is read as the parameter list, so `WHERE @rid IN ?` with [a, b] binds only a, on both wheels; pass a list by name (`IN :ids`). Not fixed here.

## Tests run (all untimed)

JVM: tests/test_vector_top_k_first.py (7), test_vector*.py, test_docs_examples.py = 123 passed (#534); test_record_id_values.py 12/12 and 103 with neighbours (#530). Native (copy of native-lib/nnext, ncol was deleted by another job during the work): #529 228 passed, 26 skipped (NOTYET), 0 failed; #531 12/12 and 127 passed, 24 skipped; #533 97 passed, 24 skipped. Not run anywhere: full suites, CI, docs builds. arcadedb-python tests ran on its src with the jars of the installed wheel, not a wheel built from that repo.

## Open

- #533 waits for #523. When main is merged into native-preview, tests/test_vector_top_k_first.py (#534) needs a NATIVE_NOT_APPLICABLE entry.
- Timed answers (B>1 multi-bucket find_nearest on the JVM wheel; native find_nearest payload) are not run: queue as ab.py studies if wanted.

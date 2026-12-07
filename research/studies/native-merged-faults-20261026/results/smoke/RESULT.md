# Merged native build: fault and concurrency probe (smoke)

VERDICT VOID (units: 28; columnar fails: 0; json-path findings: 0; engine-level findings: 6; void: 2)

## Case 1: kill -9 mid bulk load

| unit | status | kills | mid-load | acked chunks | lost | partial | torn | dup | index/scan mismatch | CHECK flags | reopen failed | colp / json crossings |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| kill-columnar-arrow-calls | PASS | 2 | 2 | 26 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 26 / 0 |
| kill-columnar-arrow-onecall | PASS | 2 | 2 | 19 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 21 / 0 |
| kill-columnar-insert_many-calls | PASS | 2 | 2 | 21 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 21 / 0 |
| kill-columnar-insert_many-onecall | VOID | 2 | 1 | 31 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 32 / 0 |
| kill-columnar-insert_many_default-onecall | PASS | 2 | 2 | 40 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 47 / 0 |
| kill-json-arrow-calls | PASS | 2 | 2 | 27 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 / 27 |
| kill-json-arrow-onecall | PASS | 2 | 2 | 34 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 / 36 |
| kill-json-insert_many-calls | PASS | 2 | 2 | 25 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 / 25 |
| kill-json-insert_many-onecall | PASS | 2 | 2 | 24 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 / 25 |
| kill-json-insert_many_default-onecall | PASS | 2 | 2 | 37 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 / 40 |

## Negative control (the verifier must flag injected faults)

PASS: clean=ok, deleted-row=ok, half-a-chunk=ok, torn-txt=ok, torn-vec=ok, missing-column=ok

## Case 4: readers during a bulk load

| unit | status | scans | partial chunk | non-contiguous | regressed | uncommitted visible | committed invisible | torn | vanished | reader errors | distinct sizes seen (min per rep) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| readers-columnar-arrow-calls | PASS | 25901 | 16 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 19 |
| readers-columnar-arrow-onecall | PASS | 26676 | 14 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 14 |
| readers-columnar-insert_many-calls | PASS | 21009 | 13 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 19 |
| readers-columnar-insert_many-onecall | PASS | 20065 | 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |
| readers-json-arrow-calls | PASS | 27165 | 13 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 18 |
| readers-json-arrow-onecall | PASS | 25534 | 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |
| readers-json-insert_many-calls | PASS | 21035 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 18 |
| readers-json-insert_many-onecall | PASS | 20314 | 11 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 16 |

## Cases 2 and 3: deterministic outcomes

| subcase | columnar ok | json ok | outcomes equal |
|---|---|---|---|
| c2-insert_many-dup_earlier_chunk-k1 | True | True | True |
| c2-insert_many-dup_earlier_chunk-k3 | True | True | True |
| c2-insert_many-dup_earlier_chunk-k7 | True | True | True |
| c2-insert_many-dup_within_chunk-k0 | True | True | True |
| c2-insert_many-dup_within_chunk-k1 | True | True | True |
| c2-insert_many-dup_within_chunk-k3 | True | True | True |
| c2-insert_many-dup_preexisting-k0 | True | True | True |
| c2-insert_many-dup_preexisting-k1 | True | True | True |
| c2-insert_many-wrong_type-k1 | True | True | True |
| c2-arrow-dup_earlier_chunk-k1 | True | True | True |
| c2-arrow-dup_earlier_chunk-k3 | True | True | True |
| c2-arrow-dup_earlier_chunk-k7 | True | True | True |
| c2-arrow-dup_within_chunk-k0 | True | True | True |
| c2-arrow-dup_within_chunk-k1 | True | True | True |
| c2-arrow-dup_within_chunk-k3 | True | True | True |
| c2-arrow-dup_preexisting-k0 | True | True | True |
| c2-arrow-dup_preexisting-k1 | True | True | True |
| c2-arrow-wrong_type-k1 | True | True | True |
| c2-insert_many_default-dup_earlier_chunk-k3 | True | True | True |
| c2-insert_many_default-dup_within_chunk-k2 | True | True | True |
| c3-ragged-columns | True | True | True |
| c3-ragged-numpy-vs-list | True | True | True |
| c3-no-columns | True | True | True |
| c3-string-as-column | True | True | True |
| c3-ragged-vectors | True | True | True |
| c3-int-past-64-bits | True | True | True |
| c3-lone-surrogate | True | True | True |
| c3-late-bad-value-earlier-chunks-stay | True | True | True |
| c3-arrow-duplicate-names | True | True | True |
| c3-arrow-unsupported-type | True | True | True |
| c3-arrow-wrong-declared-type | True | True | True |
| c3-packer-id-bytes-too-few | True | n/a (no json counterpart) | n/a |
| c3-packer-offsets-decreasing | True | n/a (no json counterpart) | n/a |
| c3-packer-offsets-past-the-bytes | True | n/a (no json counterpart) | n/a |
| c3-packer-bitmap-too-short | True | n/a (no json counterpart) | n/a |
| c3-packer-unknown-kind | True | n/a (no json counterpart) | n/a |
| c3-packer-negative-n | True | n/a (no json counterpart) | n/a |
| c3-packer-n-larger-than-the-arrays | True | n/a (no json counterpart) | n/a |
| c3-packer-late-bad-offsets-commit-100 | True | n/a (no json counterpart) | n/a |
| c3-packer-late-short-id-bytes-commit-100 | True | n/a (no json counterpart) | n/a |
| c3-packer-entry-count-not-multiple-of-six | True | n/a (no json counterpart) | n/a |
| c3-packer-two-columns-one-entry | True | n/a (no json counterpart) | n/a |
| c3-packer-usable-afterwards | True | n/a (no json counterpart) | n/a |

## Case 5: kill -9 mid GraphBatch load

| unit | status | kills | mid-load | edge-phase kills | acked v chunks | acked e chunks | lost v | lost e | partial v | torn v | torn e | dangling edges | dup | CHECK flags | list errors | adjacency (unclosed runs, max) | reopen failed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| graphbatch-default | VOID | 2 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 4000 | 0 |
| graphbatch-wal | PASS | 2 | 2 | 2 | 23 | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 24000 | 0 |

Negative control (case 5 verifier): PASS: clean=ok, vertex-delete=ok, dangling-edge=ok, lost-edge=ok, torn-edge=ok, torn-vertex=ok, half-a-chunk=ok

## Case 6: Ctrl-C (SIGINT)

| unit | status | runs | on time | KeyboardInterrupt | other outcome | late | abort/crash | follow-up failed | reopen failed | CHECK flags | partial chunk | torn | chained from ArcadeDBError | handler in child |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| sigint-fn | PASS | 3 | 3 | 3 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 | 3 | ['<built-in function default_int_handler>'] |
| sigint-insert | PASS | 3 | 3 | 3 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 | 0 | ['<built-in function default_int_handler>'] |

## Case 7: kill -9 during AsyncExecutor transaction()

| unit | status | kills | mid-load | acked tx | acked incomplete | partial tx | cross-type partial | errored tx with rows | dup | torn | index mismatch | CHECK flags | reopen failed | tx after kill (complete/total, sum) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| async-default | PASS | 2 | 2 | 1134 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 1137/1137 |
| async-p1 | PASS | 2 | 2 | 1011 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 1011/1011 |

## Differences and failures

- engine-level finding, both paths (not a columnar fail): graphbatch-default: killed mid-load, the batch leaves edge records that a vertex list does not hold (CHECK DATABASE adjacency warnings: ORPHAN RECORD, not connected, not referenced back): 2000 in 1 of 2 unfinished runs, up to 2000 in one; by design the head pointers and incoming edges connect at close(); acked edge chunks are present as records but unreachable by traversal until then
- engine-level finding, both paths (not a columnar fail): graphbatch-wal: killed mid-load, the batch leaves edge records that a vertex list does not hold (CHECK DATABASE adjacency warnings: ORPHAN RECORD, not connected, not referenced back): 20000 in 2 of 2 unfinished runs, up to 12000 in one; by design the head pointers and incoming edges connect at close(); acked edge chunks are present as records but unreachable by traversal until then
- engine-level finding, both paths (not a columnar fail): readers-columnar-arrow-calls: partial chunk visible to readers on BOTH paths (columnar 16 of 25901 scans, json 13 of 27165): engine-level, not the path
- engine-level finding, both paths (not a columnar fail): readers-columnar-arrow-onecall: partial chunk visible to readers on BOTH paths (columnar 14 of 26676 scans, json 12 of 25534): engine-level, not the path
- engine-level finding, both paths (not a columnar fail): readers-columnar-insert_many-calls: partial chunk visible to readers on BOTH paths (columnar 13 of 21009 scans, json 15 of 21035): engine-level, not the path
- engine-level finding, both paths (not a columnar fail): readers-columnar-insert_many-onecall: partial chunk visible to readers on BOTH paths (columnar 12 of 20065 scans, json 11 of 20314): engine-level, not the path
- VOID: graphbatch-default: only 0 kill(s) landed in the edge phase
- VOID: kill-columnar-insert_many-onecall: only 1/2 runs killed mid-load

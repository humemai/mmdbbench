# Merged native build: fault and concurrency probe (results)

VERDICT PASS (units: 28; columnar fails: 0; json-path findings: 0; engine-level findings: 6; void: 0)

## Case 1: kill -9 mid bulk load

| unit | status | kills | mid-load | acked chunks | lost | partial | torn | dup | index/scan mismatch | CHECK flags | reopen failed | colp / json crossings |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| kill-columnar-arrow-calls | PASS | 20 | 20 | 406 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 406 / 0 |
| kill-columnar-arrow-onecall | PASS | 20 | 20 | 335 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 354 / 0 |
| kill-columnar-insert_many-calls | PASS | 20 | 20 | 409 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 409 / 0 |
| kill-columnar-insert_many-onecall | PASS | 20 | 20 | 369 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 375 / 0 |
| kill-columnar-insert_many_default-onecall | PASS | 20 | 19 | 2133 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 2191 / 0 |
| kill-json-arrow-calls | PASS | 20 | 20 | 403 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 / 403 |
| kill-json-arrow-onecall | PASS | 20 | 20 | 316 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 / 320 |
| kill-json-insert_many-calls | PASS | 20 | 20 | 345 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 / 345 |
| kill-json-insert_many-onecall | PASS | 20 | 20 | 334 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 / 334 |
| kill-json-insert_many_default-onecall | PASS | 20 | 20 | 2101 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 / 2123 |

## Negative control (the verifier must flag injected faults)

PASS: clean=ok, deleted-row=ok, half-a-chunk=ok, torn-txt=ok, torn-vec=ok, missing-column=ok

## Case 4: readers during a bulk load

| unit | status | scans | partial chunk | non-contiguous | regressed | uncommitted visible | committed invisible | torn | vanished | reader errors | distinct sizes seen (min per rep) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| readers-columnar-arrow-calls | PASS | 84864 | 155 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 36 |
| readers-columnar-arrow-onecall | PASS | 88520 | 164 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 31 |
| readers-columnar-insert_many-calls | PASS | 62615 | 163 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 38 |
| readers-columnar-insert_many-onecall | PASS | 66106 | 146 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 36 |
| readers-json-arrow-calls | PASS | 88354 | 158 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 40 |
| readers-json-arrow-onecall | PASS | 112322 | 158 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 40 |
| readers-json-insert_many-calls | PASS | 85932 | 156 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 37 |
| readers-json-insert_many-onecall | PASS | 80456 | 147 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 39 |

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
| graphbatch-default | PASS | 20 | 20 | 18 | 817 | 415 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 320000 | 0 |
| graphbatch-wal | PASS | 20 | 20 | 20 | 863 | 456 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 350000 | 0 |

Negative control (case 5 verifier): PASS: clean=ok, vertex-delete=ok, dangling-edge=ok, lost-edge=ok, torn-edge=ok, torn-vertex=ok, half-a-chunk=ok

## Case 6: Ctrl-C (SIGINT)

| unit | status | runs | on time | KeyboardInterrupt | other outcome | late | abort/crash | follow-up failed | reopen failed | CHECK flags | partial chunk | torn | chained from ArcadeDBError | handler in child |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| sigint-fn | PASS | 20 | 20 | 20 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 | 20 | ['<built-in function default_int_handler>'] |
| sigint-insert | PASS | 20 | 20 | 20 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 | 0 | ['<built-in function default_int_handler>'] |

## Case 7: kill -9 during AsyncExecutor transaction()

| unit | status | kills | mid-load | acked tx | acked incomplete | partial tx | cross-type partial | errored tx with rows | dup | torn | index mismatch | CHECK flags | reopen failed | tx after kill (complete/total, sum) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| async-default | PASS | 20 | 20 | 58172 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 58204/58204 |
| async-p1 | PASS | 20 | 20 | 49378 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 49378/49378 |

## Differences and failures

- engine-level finding, both paths (not a columnar fail): graphbatch-default: killed mid-load, the batch leaves edge records that a vertex list does not hold (CHECK DATABASE adjacency warnings: ORPHAN RECORD, not connected, not referenced back): 1645000 in 20 of 20 unfinished runs, up to 100000 in one; by design the head pointers and incoming edges connect at close(); acked edge chunks are present as records but unreachable by traversal until then
- engine-level finding, both paths (not a columnar fail): graphbatch-wal: killed mid-load, the batch leaves edge records that a vertex list does not hold (CHECK DATABASE adjacency warnings: ORPHAN RECORD, not connected, not referenced back): 1780000 in 20 of 20 unfinished runs, up to 100000 in one; by design the head pointers and incoming edges connect at close(); acked edge chunks are present as records but unreachable by traversal until then
- engine-level finding, both paths (not a columnar fail): readers-columnar-arrow-calls: partial chunk visible to readers on BOTH paths (columnar 155 of 84864 scans, json 158 of 88354): engine-level, not the path
- engine-level finding, both paths (not a columnar fail): readers-columnar-arrow-onecall: partial chunk visible to readers on BOTH paths (columnar 164 of 88520 scans, json 158 of 112322): engine-level, not the path
- engine-level finding, both paths (not a columnar fail): readers-columnar-insert_many-calls: partial chunk visible to readers on BOTH paths (columnar 163 of 62615 scans, json 156 of 85932): engine-level, not the path
- engine-level finding, both paths (not a columnar fail): readers-columnar-insert_many-onecall: partial chunk visible to readers on BOTH paths (columnar 146 of 66106 scans, json 147 of 80456): engine-level, not the path

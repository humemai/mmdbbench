# Native columnar bulk insert: fault and concurrency probe (results)

VERDICT PASS (units: 19; columnar fails: 0; json-path findings: 0; engine-level findings: 4; void: 0)

## Case 1: kill -9 mid bulk load

| unit | status | kills | mid-load | acked chunks | lost | partial | torn | dup | index/scan mismatch | CHECK flags | reopen failed | colp / json crossings |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| kill-columnar-arrow-calls | PASS | 20 | 20 | 278 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 278 / 0 |
| kill-columnar-arrow-onecall | PASS | 20 | 20 | 433 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 451 / 0 |
| kill-columnar-insert_many-calls | PASS | 20 | 20 | 452 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 452 / 0 |
| kill-columnar-insert_many-onecall | PASS | 20 | 20 | 313 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 316 / 0 |
| kill-json-arrow-calls | PASS | 20 | 20 | 303 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 / 303 |
| kill-json-arrow-onecall | PASS | 20 | 20 | 332 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 / 332 |
| kill-json-insert_many-calls | PASS | 20 | 20 | 374 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 / 374 |
| kill-json-insert_many-onecall | PASS | 20 | 20 | 383 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 / 383 |

## Negative control (the verifier must flag injected faults)

PASS: clean=ok, deleted-row=ok, half-a-chunk=ok, torn-txt=ok, torn-vec=ok, missing-column=ok

## Case 4: readers during a bulk load

| unit | status | scans | partial chunk | non-contiguous | regressed | uncommitted visible | committed invisible | torn | vanished | reader errors | distinct sizes seen (min per rep) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| readers-columnar-arrow-calls | PASS | 113935 | 162 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 30 |
| readers-columnar-arrow-onecall | PASS | 145827 | 162 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 31 |
| readers-columnar-insert_many-calls | PASS | 123046 | 163 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 37 |
| readers-columnar-insert_many-onecall | PASS | 99729 | 177 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 37 |
| readers-json-arrow-calls | PASS | 154841 | 169 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 38 |
| readers-json-arrow-onecall | PASS | 113298 | 153 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 35 |
| readers-json-insert_many-calls | PASS | 135041 | 166 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 37 |
| readers-json-insert_many-onecall | PASS | 142861 | 167 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 40 |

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

## Differences and failures

- engine-level finding, both paths (not a columnar fail): readers-columnar-arrow-calls: partial chunk visible to readers on BOTH paths (columnar 162 of 113935 scans, json 169 of 154841): engine-level, not the path
- engine-level finding, both paths (not a columnar fail): readers-columnar-arrow-onecall: partial chunk visible to readers on BOTH paths (columnar 162 of 145827 scans, json 153 of 113298): engine-level, not the path
- engine-level finding, both paths (not a columnar fail): readers-columnar-insert_many-calls: partial chunk visible to readers on BOTH paths (columnar 163 of 123046 scans, json 166 of 135041): engine-level, not the path
- engine-level finding, both paths (not a columnar fail): readers-columnar-insert_many-onecall: partial chunk visible to readers on BOTH paths (columnar 177 of 99729 scans, json 167 of 142861): engine-level, not the path

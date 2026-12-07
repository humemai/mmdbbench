# Native columnar bulk insert: fault and concurrency probe (smoke)

VERDICT VOID (units: 19; columnar fails: 0; json-path findings: 4; void: 3)

## Case 1: kill -9 mid bulk load

| unit | status | kills | mid-load | acked chunks | lost | partial | torn | dup | index/scan mismatch | CHECK flags | reopen failed | colp / json crossings |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| kill-columnar-arrow-calls | PASS | 2 | 2 | 11 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 11 / 0 |
| kill-columnar-arrow-onecall | VOID | 2 | 0 | 40 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 40 / 0 |
| kill-columnar-insert_many-calls | PASS | 2 | 2 | 17 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 17 / 0 |
| kill-columnar-insert_many-onecall | VOID | 2 | 0 | 40 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 40 / 0 |
| kill-json-arrow-calls | PASS | 2 | 2 | 10 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 / 10 |
| kill-json-arrow-onecall | PASS | 2 | 2 | 22 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 / 30 |
| kill-json-insert_many-calls | PASS | 2 | 2 | 29 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 / 29 |
| kill-json-insert_many-onecall | VOID | 2 | 1 | 33 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 / 37 |

## Negative control (the verifier must flag injected faults)

PASS: clean=ok, deleted-row=ok, half-a-chunk=ok, torn-txt=ok, torn-vec=ok, missing-column=ok

## Case 4: readers during a bulk load

| unit | status | scans | partial chunk | non-contiguous | regressed | uncommitted visible | committed invisible | torn | vanished | reader errors | distinct sizes seen (min per rep) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| readers-columnar-arrow-calls | PASS | 25444 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |
| readers-columnar-arrow-onecall | PASS | 25670 | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 13 |
| readers-columnar-insert_many-calls | PASS | 21424 | 9 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 15 |
| readers-columnar-insert_many-onecall | PASS | 21345 | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 13 |
| readers-json-arrow-calls | PASS | 27379 | 11 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 16 |
| readers-json-arrow-onecall | PASS | 28194 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 14 |
| readers-json-insert_many-calls | PASS | 10739 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 14 |
| readers-json-insert_many-onecall | PASS | 22021 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 14 |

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

- json-path finding (not a columnar fail): readers-columnar-arrow-calls: partial chunk visible to readers on BOTH paths (columnar 5 of 25444 scans, json 11 of 27379): engine-level, not the path
- json-path finding (not a columnar fail): readers-columnar-arrow-onecall: partial chunk visible to readers on BOTH paths (columnar 10 of 25670 scans, json 7 of 28194): engine-level, not the path
- json-path finding (not a columnar fail): readers-columnar-insert_many-calls: partial chunk visible to readers on BOTH paths (columnar 9 of 21424 scans, json 6 of 10739): engine-level, not the path
- json-path finding (not a columnar fail): readers-columnar-insert_many-onecall: partial chunk visible to readers on BOTH paths (columnar 3 of 21345 scans, json 5 of 22021): engine-level, not the path
- VOID: kill-columnar-arrow-onecall: only 0/2 runs killed mid-load
- VOID: kill-columnar-insert_many-onecall: only 0/2 runs killed mid-load
- VOID: kill-json-insert_many-onecall: only 1/2 runs killed mid-load

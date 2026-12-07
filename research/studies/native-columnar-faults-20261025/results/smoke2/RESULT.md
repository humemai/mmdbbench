# Native columnar bulk insert: fault and concurrency probe (smoke2)

VERDICT PASS (units: 8; columnar fails: 0; json-path findings: 0; engine-level findings: 0; void: 0)

## Case 1: kill -9 mid bulk load

| unit | status | kills | mid-load | acked chunks | lost | partial | torn | dup | index/scan mismatch | CHECK flags | reopen failed | colp / json crossings |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| kill-columnar-arrow-calls | PASS | 3 | 3 | 73 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 73 / 0 |
| kill-columnar-arrow-onecall | PASS | 3 | 3 | 77 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 79 / 0 |
| kill-columnar-insert_many-calls | PASS | 3 | 3 | 66 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 66 / 0 |
| kill-columnar-insert_many-onecall | PASS | 3 | 3 | 32 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 32 / 0 |
| kill-json-arrow-calls | PASS | 3 | 3 | 60 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 / 60 |
| kill-json-arrow-onecall | PASS | 3 | 3 | 39 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 / 40 |
| kill-json-insert_many-calls | PASS | 3 | 3 | 74 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 / 74 |
| kill-json-insert_many-onecall | PASS | 3 | 3 | 32 | 0 | 0 | 0 | 0 | 0 | [] | 0 | 0 / 32 |

## Negative control (the verifier must flag injected faults)

not run

## Case 4: readers during a bulk load

| unit | status | scans | partial chunk | non-contiguous | regressed | uncommitted visible | committed invisible | torn | vanished | reader errors | distinct sizes seen (min per rep) |
|---|---|---|---|---|---|---|---|---|---|---|---|

## Cases 2 and 3: deterministic outcomes

| subcase | columnar ok | json ok | outcomes equal |
|---|---|---|---|

## Differences and failures

- none

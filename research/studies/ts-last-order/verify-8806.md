Verified on the merge, `45004cd49e` (engine built from it), against `3d5e1a514c`, the build this was filed on, with the repro from the issue. Temurin 25 with compact object headers and Temurin 21 give the same counts:

| | `3d5e1a514c` | `45004cd49e` |
|---|---|---|
| `SELECT count(*) ... WHERE host = 'host_7'`, through the index | 12,589 | 30,000 |
| `index.range([host], [host])`: entries, first ts | 12,589, 87750 | 30,000, 0 |
| `DELETE FROM Point WHERE host = 'host_7'` | 12,589 deleted, 17,411 left | 30,000 deleted, 0 left |
| `UPDATE Point SET flagged = true WHERE host = 'host_3'` | 22,595 updated | 30,000 updated |

The same after closing and reopening the database. Thank you for the quick fix.

# ts-high-embedded-20261016: is the embedded time series q_high gap the Python boundary? (not reproduced)

Gap triage 2026-10-16 (repros/gap-triage-20261016): `arcadedb_ts_native` (embedded) high-usage p50 7,118 ms at ts1000 (3 censored reps), 7.5x the median comparator, against 1,826 ms for the served arm of the same engine. The result is 393k rows.

Repro (`boundary.py`, wheel 26.10.2, laptop cores 6-7, `-Xmx6g`, not gated for quiet, relative only): 1,000 hosts x 25,920 points (25.92M, the lane's DDL and columnar append), the lane's q_high text, 432,181 rows returned. Median of five interleaved rounds:

| path | median ms | min | max |
|---|---|---|---|
| engine only (count over the same subquery) | 1018 | 822 | 1191 |
| `to_list()` (what the lane does) | 2213 | 1656 | 2640 |
| `to_json_list()` | 1689 | 1604 | 1950 |
| iterate the rows without converting them | 3042 | 1612 | 3294 |

The boundary adds about 1.2 s for 432k rows (2.7 us per row) on top of 1.0 s of engine; nothing here comes near the 5 s extra of the embedded lane arm on mini. Not reproduced, so no issue: the gap may be mini-specific (page cache state after the load, heap at the cell cap, the 3 censored reps) or the lane's state at query time. Next look: the 26.10.2 pass rows for the same cell (embedded against served, with the fields the pass-2 harness adds); reproduce on the laptop only if the embedded arm is again much slower than the served arm.

DB (892 MB, `~/build-scratch/ts-high-emb`) removed after the run.

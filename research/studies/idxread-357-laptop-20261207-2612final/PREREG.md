# idxread-357: the read side of the index recommendation (ArcadeData/arcadedb-python #357)

Written before the first timed run. A change of arms, sizes, thresholds or pins after a timed run is a new study with a new note first.

Question: what does a read cost with no index, NOTUNIQUE, UNIQUE (LSM tree) or UNIQUE_HASH, with the index built before the bulk load or after it, on each wheel and for an integer and a string key?

Cells: wheel (native `arcadedb`, JVM `arcadedb-jvm`, both at 26.12.1.dev2, the newest on PyPI on 2026-12-05, the final 26.12.1 is a new kit) x key type (int, str) x index (none, NOTUNIQUE/UNIQUE/UNIQUE_HASH each before and after the load) = 7 configs, plus a control (UNIQUE before the load, run a second time per round). One fresh process per cell, 500,000 rows loaded with `insert_many` in a shuffled key order, heap 1 GB on both wheels, two pinned cores of a laptop compare lane. 7 rounds, the cell order shuffled in every round (seeded by the round), none/before-load identical to none/after-load so none runs once.

Figures: median time per call in microseconds of the same SQL text with `to_list()`: point hit (`WHERE k = ?`, 2,000 calls indexed, 20 without an index), point miss (same), range of 100 keys (`k >= ? AND k < ?`, 500 calls where an ordered index can serve it, else 20), `ORDER BY k LIMIT 100` (20 calls). Information only: load time, index build time, database size, peak RSS (the write side is #362).

Validity: every call's answer is checked (one row with the key, no row for a miss, 100 rows for a range, 100 sorted rows from the smallest key); the stored row count and the index (type and uniqueness, from `schema:indexes`) must be the ones asked for; the backend of the wheel must be the one asked for. A failed check makes the cell failed, and the run exits 6.

Verdict per figure: the ratio to the no-index cell of the same round, median over rounds with a 95% bootstrap interval (10,000 resamples, seed 1). INVALID when the control's median ratio (the second run of one cell over the first) is outside 1.00 +/- 0.05. WEAK when fewer than 3 pairs or the interval is wider than 0.20 of the median. Otherwise FASTER (upper end below 0.95), SLOWER (lower end above 1.05) or SAME. INVALID and WEAK report no result. No round is added because a result looks close.

Smoke: `OUT=smoke` runs every cell once at 3,000 rows on the newest released wheels (26.11.1.post4). It checks the kit and is never read as a result; `main` runs only after a smoke of the same kit passed.

Limits: one host, one key column, 500,000 rows, a single type, one thread, a warm process, the default engine settings. Not measured: other row counts, composite keys, null keys, concurrent writers.

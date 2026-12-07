## Filter scan-below rerun: Amendment 1 to rule T58 (written 2026-11-09 00:59 KST, AFTER the first smoke of the test line, BEFORE the registered study has run)

Private notes, never push. Why this exists. The queue ran `ownvec-filter-scanbelow-test` (the smoke: sift128, n 3000, nq 50, pinned build `981b0b753374`) and its step 4 failed the assertion that the recall10 of scanBelow 0.03 is within 0.0005 of the control, for arm tier default, pattern clustered, ef 50, s 0.5: 0.998 against 1.0. The three rows (scanBelow 0.03, 0.1 and the control) come from three separate builds of the index, and the tier arm seals its segments on a timer: the `tier_segmentSizes` of the three rows are `2028;972`, `2020;980` and `2022;978`. The answers were compared across different indexes, so the difference is a difference of layout, and the registered comparison cannot say anything about the option. The graph arms and the tier cap 1 arm (equal layouts in the three builds of the smoke) passed. At n = 100000 and nq = 1000 with k = 10 one neighbour is 0.0001 of recall10, so the same build-to-build spread breaks the tolerance of 0.0005 in the real run too. This is a flaw of the design of T58 c, found before any real row exists; nothing of the study has run.

### What changes

T58 c, and every other answers-equal figure of T58, compares the recall10 of a setting above 0 with the control (and with the fix9 row) ONLY between rows whose `tier_segmentSizes` are equal. The graph arms have no such column (one graph, one layout) and are compared as before. For a tier arm a missing `tier_segmentSizes` on either row counts as unequal.

- Where the layouts differ the cell is reported as "not comparable (layout differs)". It counts neither as holding nor as failing.
- The report states, per arm, how many cells were not comparable, and in total.
- If more than half of the cells of an (arm, setting) are not comparable, the verdict for that arm is "not decidable from this run": no pass claim is made for it, and the overall T58 c line names the arms.
- The leg against the fix9 row is a different build with its own layout (the fix9 tier rows have `8000;8000;8000;8000;42019;25981`): it is made only where that layout equals the row's, and dropped otherwise. The count of dropped fix9 legs is printed. The leg against the same-build control decides whether a cell is comparable.
- The walk-path check of T58 c (`calls_p50_frac` below 0.5 at s = 0.5 and 0.1 under scanBelow 0.03) compares no second row, so it is not an answers-equal comparison and is applied to every cell, comparable or not. A violation fails T58 c.
- The scorer prints the segment layouts it compared in the table, so a reader sees which cells were set aside and why.

The mechanism claim is unchanged: the option, when it does not choose the scan, does not change the walk. Only the population on which recall10 may be compared changes. T58 a and b, T59 and every other rule, bar, tolerance (0.0005), cell and arm stay as registered. A run in which every tier cell is not comparable passes no claim for the tier arms; the graph arms, which have one layout, carry the T58 c reading, and deciding the tier arms later, if wanted, needs a new experiment that fixes the layout.

### Readings in advance

| Result | Reading |
|---|---|
| graph arms hold, tier arms mostly not comparable | the option leaves the walk's answers as they were on the arms that have one layout; for the tier arms the run cannot say, and the report does not claim it. |
| a tier cell with equal layouts differs by more than 0.0005 | that is the option's: it fails, as before the amendment. |
| every cell comparable and within 0.0005 | HOLDS as registered. |

### Where it is applied

- `research/own-vector-filter-scanbelow-rerun-20261108.py`: the T58 c block (layout helpers, per-cell "not comparable (layout differs)", the per-arm table with the counts and the "not decidable from this run" verdict); the `--selftest` gained a tier layout column, a case of differing layouts (neither holds nor fails, tier arms not decidable, graph arms hold) and a case of equal layouts with a differing recall (fails).
- `repros/own-vector-20261107/filter-scanbelow/test_scanbelow.sh`, step 4/4: the recall-equality assertion applies only where `tier_segmentSizes` of the two rows are equal (the column must be present on tier rows and absent on graph rows), and the number of cells not comparable is printed. Run against the rows of the failed smoke (`results-filter-scanbelow-981b0b753374-sift128-smoke-20261109005435/filter.jsonl`, read only) the new assertions pass: 18 cells with equal layout within 0.0005, 6 not comparable (all tier default).
- Queue: the runner never retries a failed name, so the lines are copied as `ownvec-filter-scanbelow-test2`, `ownvec-sift128-filter-scanbelow2` and `ownvec-dbpedia768-filter-scanbelow2` (MEASURE-QUEUE.txt), with their markers and logs renamed.

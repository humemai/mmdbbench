<!-- REMOVE WHEN: the bucket-freespace study is finished and its figures are in the report. -->
# control-check: where does `reinsert_tiny` put its rows? (UNTIMED, laptop, 2026-10-24, one run per arm)

Question: the laptop run (`../../bucket-freespace-ab-laptop-20261023/README.md`) found the control `reinsert_tiny_warm` moved (r = 0.786 [0.770, 0.820]) although the probe assumed #10577 does not change it. #10577's shortcut applies to hole-free pages a transaction keeps appending to. Does the reinsert fill holes in old pages, or append to new hole-free pages?

Method: `control_check.py ARM` (SQL `SELECT a, @rid` for the placement; the engine's `getTotalPages()` and `getMaxRecordsInPage()` only as a cross-check) on the two prepared trees (`../tree-A`, `../tree-B`), through `job.sh` in `quiet_build.sh`, raw output `out.txt`. Same sizes as `probe.py` (N = 400,000 tiny rows, 1 bucket, `DELETE ... WHERE a % 10 < 3` = 120,000 rows, then `insert_many`), plus a diagnostic with a 0.1N reinsert (40,000 rows, fewer than the 120,000 holes). Page of a RID = position // 2048 (bucket max records per page; page size 65,536 B; `pages_after_reinsert` equals the engine's total pages in every case). "Old page" = a page that existed before the reinsert. A first attempt that guessed the page width from the first gap in positions gave a wrong width (151,552) and is discarded.

| phase | arm | deleted | reinserted | on old pages | on new pages | frac new pages | frac in a deleted slot | pages after fill | after delete | after reinsert | old pages touched | new pages used |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| r30 = the probe (0.3N) | A | 120000 | 120000 | 53853 | 66147 | 0.551225 | 0.440742 | 200 | 200 | 234 | 140 | 34 |
| r30 = the probe (0.3N) | B | 120000 | 120000 | 53853 | 66147 | 0.551225 | 0.440742 | 200 | 200 | 234 | 140 | 34 |
| r10 = diagnostic (0.1N) | A | 120000 | 40000 | 40000 | 0 | 0.000000 | 0.981275 | 200 | 200 | 200 | 104 | 0 |
| r10 = diagnostic (0.1N) | B | 120000 | 40000 | 38742 | 1258 | 0.031450 | 0.944450 | 200 | 200 | 201 | 100 | 1 |

## Result
- r30 (the probe's reinsert): both arms place identically, to the row: 66147 of 120000 rows (55.1%) go to 34 NEW pages (about 1980 rows each, i.e. full pages the transaction keeps appending to), only 53853 (44.9%) fill holes, and the holes of 60 of the 200 old pages stay unused. Pages go 200 -> 234. Same placement on both arms: **True**.
- **The control is mis-specified.** The majority of its rows take the hole-free append path that #10577 speeds up, so `reinsert_tiny` is not "the hole path". Rough check, not a measurement: if the 55% of rows on new pages gained like the headline (laptop `ins_many_tiny_warm` r = 0.473) and the rest did not move, the control would read r = 0.71; the laptop measured 0.786. The direction and size fit; the per-row cost of the two paths is not equal, so this is only a plausibility check.
- r10 (0.1N, fewer rows than holes): arm A puts 100% on old pages, but arm B puts 1258 rows (3.1%) on ONE new page (201 pages vs 200) although holes remain. So the PR does change placement slightly in this case (one run per arm, not repeated; differing keys: reinsert.engine_total_pages, reinserted_on_old_pages, reinserted_on_new_pages, frac_old_pages, frac_new_pages, new_pages_used, old_pages_touched). Worth a look upstream (a page the shortcut treats as full too early?), not a verdict.
- `CHECK DATABASE` totalErrors: A 0, B 0.

## A corrected control for a new pre-registered run
Replace `reinsert_tiny` (delete 30%, reinsert 0.3N) by a reinsert of FEWER rows than the holes, so that holes absorb it: delete 30% (`a % 10 < 3`, spread over every page) and reinsert 0.05N to 0.1N. Pre-register the placement as a gate: run `control_check.py` first with the exact sizes and keep the figure only if the fraction of reinserted rows on new pages is below 1% on BOTH arms and the page counts of the arms are equal (0.1N fails this on B: 3.1%; 0.05N is untested, run it before registering). If no fraction passes the gate, drop the hole-path control and keep only the page-bound control `ins_many_p6400_warm`. Also rename it: "reinsert into holes", with its measured new-page fraction beside it.

## Update 2026-10-24 (repeat, `repeat/`): the 3.1% on arm B is not #10577
Repeated 3x per build (A 564fcc964f, B 733686c048, M main d9faba8ca3), plus 0.05N and 0.2N: see `repeat/out.txt` (these runs scan between steps, as above), `repeat/out2.txt` (no scan), `repeat/out3.txt` (gather counters), `repeat/out4.txt` (Java), `repeat/ISSUE-DRAFT.md`.
- With the scans of control_check.py, 0.1N and 0.05N put 100% on old pages on A, B and M in all 3 repeats (the 1,258 rows on a new page of the first B run did not recur; that run was a second type in a database that had just done the 0.3N phase).
- Without a scan between delete and reinsert, A, B and M all put the same ~38,743 rows on old pages and the rest on new pages (0.1N: 1,257-1,259 rows on 1 new page on every build, A included).
- Cause: the free-space gather is throttled to once per 5 s; a bucket filled and deleted from in a few seconds has ~100 of 200 pages listed, so the allocator extends the file while ~100 pages with room are unlisted. After a 6 s wait the old pages take 53,853 rows. So the placement is a timing effect on all builds, not a #10577 regression. At 0.2N the builds differ (A 214 pages, B/M 221) only through timing.

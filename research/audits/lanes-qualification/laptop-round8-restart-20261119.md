# Laptop pilot (plan 1fd0c539d23d): round 8 restarted whole, decided 2026-11-19 23:55 KST, before any round 8 figure was read

What happened: the run of rounds 4 to 10 started 2026-11-18 and was stopped by me on 2026-11-19 morning when the owner came back, during round 8 (35 runs of round 8 had rows, 5 of them `failed` with "the probe ended with a partial result without being stopped", the stop). Tonight (the owner asleep) a restart of rounds 8 to 10 at 23:30 KST was refused three times in a row (`foreign-load` 0.50 to 0.88 cores on the lane cores: the owner's desktop and my VS Code session) and each refusal wrote a `failed` row, so three more runs of round 8 had rows and would never run again.

Decision: a round must be a block of runs a few minutes apart (docs/qualification.md, "Order"); round 8 would otherwise span 15 hours and two window conditions. So ALL rows of round 8 (54 rows: 47 ok and 7 failed) are set aside, not dropped, in `rows-round8-first-attempt-20261119.jsonl` (the original file is `rows.jsonl.orig-20261119`), and round 8 runs again whole, then rounds 9 and 10, in the same plan, with nothing changed. The set-aside rows are not read for a result. The decision was made on the timing and the refusals only.

Also: during this run my session stays idle (VS Code is foreign load on the lane cores) and the hourly checks are stopped for the night.

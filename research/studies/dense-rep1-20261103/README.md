# Why the dense large-tier cells of qC06 (rep 1) ran slow, 2026-11-03

Read-only audit (nothing on the mini was changed: only reads of `/var/log/sysstat`, the journal, `~/.local/state/mini-wear` and file stats). Every figure below is copied from the script output that follows verbatim after the line "Script output"; regenerate with `python3 -I dense_rep1.py > output.md`. `export_sar.sh` turned the mini's sysstat files into the CSVs under `inputs/sar/` (`sadf -d -U`). Other inputs under `inputs/` are copies of the turbo audit's rows, manifests, STATUS excerpt and kernel journal, plus the pulls named in the sections below. Context: `repros/turbo-audit-20261103/README.md`, DECISIONS #228 and #234.

## Answer in four lines

- Most likely cause: during qC06 the P-cores ran at a much lower clock than in qC22's unthrottled cells, because heat removal was about 3 times worse. Rep 1 used about the same number of busy cores as the later reps (9.1 to 11.6 of 12 in all reps for the four all-core engines) while its CPU-seconds fell by the same factor as its wall time from rep 1 to rep 2 and 3, so each busy core did 1.9 to 3.4 times less work per second in rep 1. The kernel throttle counters (`thr ms/s`) did NOT show it, so the old throttle reading ("75 ms/s median, so not thermal") is not evidence against it.
- Direct clock evidence exists only for rep 3 (the wear sampler started 2026-11-02): there the cells at 2500 MHz in every busy sample (the five search cells, `main`) ran 1.57 to 1.64 times faster than the multipass builds of the same backends, which had 60 to 80 % of busy samples below 2500 MHz (down to 200 MHz). For rep 1 the clock is inferred (section 10): implied mean clock 735 to 872 MHz for pgvector, mongodb, duckdb_vss and ladybug, and the pre-cell gate saw the box cool 3 times slower in qC06 (1.89 C/min) than in qC22 (6.32 C/min) from the same start temperature.
- Rejected by the data: cold page cache, backup or any other host load, IO, memory pressure, swap, a changed dataset, a changed index or memory configuration.
- Paper: do not use qC06 (rep 1), and by the same logic no rep, as a speed reference for dense deep10m build, index-phase or query numbers; report the large dense tier only from cells whose clock was recorded at 2500 MHz. Today no such cell is landable (the only cells with that evidence are qC22 `main` rows, run at hold 0, which #234 excludes). Details and limits in the last section.


## What the table shows (section 1 and 2 of the output)

- The excess of rep 1 over rep 2 sits entirely in the index-build phase: build excess equals index excess for pgvector, mongodb, duckdb_vss and ladybug, ingest ratio rep 2 over rep 1 is 0.97 to 1.01 (a cold-cache first touch would hit ingest, which reads the dataset). Arangodb: 807 of 844 s in the index phase.
- CPU-seconds fall with the wall: cgroup CPU-seconds ratio rep 2 over rep 1 equals the build ratio (pgvector 0.53 and 0.54, mongodb 0.46 and 0.49, duckdb_vss 0.48 and 0.48, ladybug 0.39 and 0.40), and the busy-core counts are the same in all reps. Equal busy cores, 1.9 to 3.4 times the CPU-seconds for the same work: a per-core throughput loss, not waiting, not an IO stall, not a lost cpuset.
- The control: the single-threaded sqlite_vec build is 103.2 s in rep 1 and 103.4 s in rep 2 although its rep-1 cell ended at 88 C. Single-core work did not see the 1.9 to 3.4 times factor, so it is specific to all-core load.
- The multipass overlay rows are a second, independent build of the same cell in the same stage (section 1b, 8): they repeat the pattern (rep 1 slow for all four all-core engines) and add the rep-3 split below.

## Hypotheses, ranked by evidence

### (a) Thermal throttling: SUPPORTED, with the caveat that the kernel counters do not carry it

- Section 9, rep 3 (the only rep with clock samples, every 5 min): `main` cells of pgvector, mongodb, duckdb_vss and arangodb had mean busy P-core clock 2500 MHz and were fastest; the `mp` cells of the same backends had 60 to 80 % of busy samples below 2500 MHz and ran 1.57 to 1.64 times longer (clock model predicts 1.64 to 2.23). Throttle counters agree there for pgvector, mongodb and duckdb_vss (`thr ms/s` 0 to 29 on `main`, 428 to 486 on `mp`); arangodb has 173 on `main` and 300 on `mp`.
- Section 3: across all 15 main cells the rank correlation of slowdown with `thr ms/s` is only 0.25 and with `thr ev/s` 0.41, and for the multipass rows it is negative (-0.67): rep 1 had lower `thr ms/s` than rep 2 for pgvector (198 against 230), mongodb (92 against 408) and duckdb_vss (94 against 389), about equal for ladybug (329 against 340), yet was the slowest of the three reps for all of them. The counters count thermal-interrupt time, not the loss of clock; they cannot rank rep 1 against rep 2 or 3.
- Section 10: the implied rep-1 clock (assumption: time proportional to 1/clock, fastest cell at 2500 MHz) is 735, 792, 830 and 872 MHz for pgvector, mongodb, duckdb_vss, ladybug; rep 2 is 1365 to 2473 MHz. The sampler saw clocks as low as 200 MHz in rep 3, so such values are inside the observed range.
- Section 10 and 11: the gate's cool-down rate from 86 to 91 C is 1.89 C/min in qC06 (n 11), 5.09 in qC14 (n 6), 6.32 in qC22 (n 5); the campaign-wide daily median gate waits are 502 s and 602 s on 10-28 and 10-29 against 291 to 322 s on 10-26 and 10-27 and 301 s on 10-30. The daily waits are confounded by what ran on the day (dense cells end hot), the per-stage cool-down rate is less so. Cooling of the box (ambient, fan, dust, airflow) was worse during qC06 than in the other two dense stages; this audit cannot say why.
- What was not observed: no clock sample exists for qC06 or qC14 (the sampler's first clock row is 11-02T05:18), so rep 1's clock is inferred, not measured. Rep 3 `main` cells have too few busy samples (2 to 3 per cell) for a per-cell clock, only for the 2500 versus below-2500 split.

### (b) Cold page cache: REJECTED

- Dataset `deep_base.npy` (3658 MiB) has a July mtime, so it did not change between reps (sha256 not computed on the benchmark host). The cgroup read counters in the load phase are 0.0 to 42.6 MiB in every cell and rep (a cold read would show at least 3658 MiB), the sar NVMe read volume is 0.0 to 0.3 GB per cell in every rep, major faults at most 0.13 per second, and the page cache at cell start was 13 to 51 GB in every rep (section 4).
- The ingest ratio is 1.0 (above), and the slowdown is in the CPU-bound index phase.
- No drop-caches line in STATUS.txt or the three journal windows (section 4).

### (c) Concurrent host load: REJECTED

- The backup timer overlapped 271 s of rep 1's cell windows (pgvector multipass only), 162 s of rep 2 and 766 s of rep 3 (section 5). Rep 3 had the most overlap and was the fastest. The 4-hourly schedule exists only from 11-02; before that the unit ran once a day at 00:00 (journal). The wear sampler (5 min, Nice 19) exists only in rep 3's era.
- CPU used outside the cell containers: median 0.16 cores in rep 1 (max 0.67), against -0.10 and -0.14 in reps 2 and 3 (section 5); E-cores 12-19 busy 0.42, 0.28 and 0.09 cores. Neither can carry a 1.9 to 3.4 times slowdown on 11 busy cores. System-time share is 0.3 to 2.0 % for the four all-core engines (section 5b; arangodb 24 to 36 %, highest in rep 1); direct reclaim at most 0.8 per second, swap use at most 19 MB, no OOM, SMART, NVMe or hung-task line in the three journal windows (`inputs/journal_windows_qC06_qC14_qC22.txt`). The only system timers in the qC06 window are the usual daily ones (apt, man-db, logrotate, fwupd, sysstat); no scrub or other long job fell in it.

### (d) Configuration: REJECTED as the cause, with two things to know

- Identical in all six backends over the three reps: heap 24g, mem 36g, client 8g, cpuset 0-11, server image digests, engine and backend versions, index parameters (m 32, ef_construction 100, nlists), n_docs, dims, durability (section 6).
- Differences (section 6): the idle-state hold is 10 us in reps 1 and 2 and 0 in rep 3 (#234); the client image digest (and mongo-search for mongodb, dense for duckdb_vss and sqlite_vec) is a different one in each rep; the rows of reps 2 and 3 record the `queries` and `idle` phases that rep 1 lacks (the close phase of #556, merged between rep 1 and rep 2, dense lane only). None of these can make rep 2 and rep 3 both faster than rep 1 by a thermal-looking factor that tracks clock samples inside rep 3. The image contents were not inspected (docker is off limits here) and the #556 diff was not read; the claim is only that the recorded configuration does not separate rep 1 from rep 2.
- Rep 3 is faster than rep 2 although its hold is 0 (not 10), so the hold does not explain rep 1 either way.

### (e) Anything else

- Order within the stage: the cells ran in the same order in all three stages (section 7); arangodb, the first cell, is the least affected, so no first-cell effect.
- `thermald` was stopped on 2026-10-24T06:32 and was still stopped through all three stages (`inputs/thermald_knobs.txt`); it is the same in all reps, so it is not a differential. It was started again on 2026-11-03T12:20:39 UTC (not by this audit): any cell timed after that point, including the running qC22 ladybug multipass cell, has a different thermal regime from every row analysed here.
- `intel_pstate` is active, governor `powersave`, max 2500 MHz, turbo off, RAPL PL1 45 W and PL2 64 W at the time of the pull. These are present settings; the past values during qC06 are not recorded.
- The kernel throttle journal lines (`journal_kernel.txt`) start 10-29T10:24, after the first 14 h of qC06, so they cannot be used for the qC06 builds that ran before that (only the counters in the rows cover them).

## Most likely cause and the one measurement that would settle it

Thermal clock-down of the P-cores under all-core load, much stronger in qC06 because heat removal was about 3 times worse (cool-down 1.89 C/min against 5.09 and 6.32). It explains why only all-core builds were affected (single-thread sqlite_vec was not), why CPU-seconds scale with wall, why host load, IO and cache are irrelevant, and the rep-3 `main` versus `mp` split to within the 1/clock model. It is inferred for rep 1 and rep 2, measured only in rep 3.

To settle it without a campaign: record the P-core clock per cell (read `scaling_cur_freq` of cpuset CPUs every 10 to 30 s during the cell and store min, mean and the share below 2500 MHz in the row, next to `host_throttled_ms`), and re-time one cheap all-core cell (pgvector deep1m or a duckdb_vss build) on a cold and on a hot box with that probe on; the wear sampler's `p_mhz` column already does this at 5 min resolution and only needs a finer period during a cell.

## Recommendation for the paper (what the evidence supports)

1. Do not keep qC06 rows as the reference for the dense large tier. Build and index-phase times of rep 1 are 1.9 to 3.4 times those of the later reps for pgvector, mongodb, duckdb_vss and ladybug (section 2: rep 2 over rep 1 0.39 to 0.54 on build, rep 3 over rep 1 0.29 to 0.35 for these four), and that gap tracks a thermal condition, not the engines. Query p50 moves less and not in rank order (rep 2 over rep 1 0.64 to 0.88; rep 3 over rep 1 0.38 to 1.21 across the same four), so query columns of the dense large tier also depend on the cell's thermal state. Excluding qC06 from the dense large-tier build and index columns is supported; the ingest phase is not affected in rep 2 (ratio 0.97 to 1.01) and is slower at hold 0 in rep 3.
2. Excluding qC14 alone (#228) is not the consistent choice: qC14 is also below the unthrottled speed for four of five all-core engines (implied clock 1365 to 1714 MHz for pgvector, mongodb, duckdb_vss, 2468 for arangodb and 2181 for ladybug main), so it is as thermally affected as the rest and carries no visible turbo gain beyond rep 3 `main`. Whatever is published for the dense large tier needs a per-cell clock criterion, not a per-stage one.
3. The only evidence-backed clean set today is the rep-3 `main` cells that sat at 2500 MHz in every busy sample (arangodb, pgvector, mongodb, duckdb_vss), but they ran at hold 0 and #234 excludes them at landing, and ladybug `main` was below 2500 MHz in 42 % of busy samples. So the dense large tier has no landable clean cell yet; the #234 re-run of qC22 at hold 10 us should carry the clock probe above and be judged by it. Single-threaded sqlite_vec (rep 1 equals rep 2 to 0.2 %) is the only engine whose rep 1 is usable as it stands.
4. In the method section, say that all-core dense builds on the mini are sensitive to package temperature (clock fell as low as 200 MHz in sampled seconds), that a 70 C pre-cell gate bounds the start but not the sustained clock, and that every dense large-tier cell is reported with its measured clock. Do not say the three reps measure the same thing.

Limits: one machine, one cell per backend and rep, the cool-down comparison uses n 5 to 11 gate waits per stage, clock samples every 5 min cover only rep 3 and 2 to 5 busy samples per cell, the 1/clock model is approximate (it predicted 1.64 to 2.23 against 1.57 to 1.64 observed), kernel throttle counters did not discriminate and so the thermal claim for rep 1 rests on the cool-down rate, the CPU-seconds identity and the implied clock rather than on a clock reading; correlation here is not intervention (no toggle run was made).

# Script output (verbatim, `output.md`)

# Dense deep10m rep 1 (qC06) against reps 2 and 3: script output

Every figure below is computed by `dense_rep1.py` from the copies under `inputs/`. Cell window = from the end of its pre-cell TEMP GATE wait (STATUS.txt) to the start of the next cell's gate wait (or the stage's overlay line for the last cell). `main` = the search row (build, queries); `mp` = the multipass overlay row (a second, independent build of the same cell in the same stage). rep 1 = qC06, rep 2 = qC14 (excluded as turbo-affected, DECISIONS #228), rep 3 = qC22 (turbo guarded, idle-state hold 0 us, DECISIONS #234).

## 0. Window check (main row `ts_utc` is the END of the cell; difference to the STATUS-derived end)

- main cells: 18; |row ts_utc - derived end|: median 4 s, max 12 s
- sar samples: 940 (10 min); per-cell coverage (share of the cell window covered by samples): min 1.00
- backup runs in the journal: 13; with a recorded end 7; median wall 264 s (runs without an end line are given this length and flagged `?`)
- kernel 'above threshold' lines in the journal copy: 1872 (first 10-29T10:24 UTC)

## 1. Per-cell table (main rows)

`build` = build_s; `ingest`/`index` = its two parts; `p50` = query_p50_ms; `cpu cores` = cgroup cpu seconds (server + client) per wall second of the cell; `thr ms/s` = host thermal-throttle ms per wall second (row counters); `thr ev/s` = throttle events per second; `T start/end` = package C at row start/end; `gate` = pre-cell wait (s); `bk s` = seconds of backup-repos running in the cell (`?` = end not in journal); `busy 0-11` / `busy 12-19` = cores busy (sar); `outside` = sar busy cores (all 20) minus cgroup cores = CPU use by everything outside the cell's containers.

| backend | rep | stage | order | wall s | build s | ingest s | index s | p50 ms | cpu cores | thr ms/s | thr ev/s | T start/end | gate s | bk s | busy 0-11 | busy 12-19 | outside | dma us |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| arangodb | 1 | qC06 | 1/12 | 4129 | 3325 | 1233 | 2091 | 12.8 | 6.51 | 284 | 141 | 72/88 | 241 | 0 | 6.48 | 0.14 | 0.11 | 10 |
| arangodb | 2 | qC14 | 1/12 | 3029 | 2481 | 1196 | 1284 | 9.8 | 5.60 | 183 | 88 | 67/79 | 0 | 0 | 5.58 | 0.17 | 0.15 | 10 |
| arangodb | 3 | qC22 | 1/12 | 3167 | 2449 | 1785 | 664 | 12.1 | 3.30 | 173 | 44 | 73/67 | 171 | 244 | 3.36 | 0.07 | 0.13 | 0 |
| pgvector | 1 | qC06 | 3/12 | 3737 | 3690 | 29 | 3659 | 5.4 | 11.57 | 198 | 105 | 72/88 | 511 | 0 | 11.35 | 0.43 | 0.20 | 10 |
| pgvector | 2 | qC14 | 3/12 | 2027 | 1986 | 30 | 1955 | 3.5 | 11.41 | 230 | 111 | 68/83 | 462 | 0 | 10.79 | 0.37 | -0.25 | 10 |
| pgvector | 3 | qC22 | 3/12 | 1131 | 1084 | 45 | 1039 | 3.6 | 10.67 | 14 | 10 | 72/81 | 261 | 0 | 10.01 | 0.10 | -0.56 | 0 |
| mongodb | 1 | qC06 | 5/12 | 3533 | 3311 | 211 | 3089 | 36.8 | 11.15 | 92 | 58 | 72/89 | 602 | 0 | 10.79 | 0.41 | 0.05 | 10 |
| mongodb | 2 | qC14 | 5/12 | 1744 | 1623 | 212 | 1405 | 32.5 | 10.42 | 408 | 168 | 72/89 | 672 | 0 | 9.41 | 0.30 | -0.71 | 10 |
| mongodb | 3 | qC22 | 5/12 | 1135 | 1049 | 272 | 773 | 13.9 | 9.06 | 29 | 5 | 77/85 | 121 | 0 | 8.55 | 0.15 | -0.35 | 0 |
| duckdb_vss | 1 | qC06 | 7/12 | 3064 | 2995 | 34 | 2958 | 5.4 | 11.61 | 94 | 53 | 70/88 | 672 | 0 | 11.47 | 0.49 | 0.35 | 10 |
| duckdb_vss | 2 | qC14 | 7/12 | 1484 | 1451 | 35 | 1413 | 3.6 | 11.45 | 389 | 177 | 72/87 | 101 | 0 | 10.32 | 0.26 | -0.88 | 10 |
| duckdb_vss | 3 | qC22 | 7/12 | 1030 | 994 | 57 | 934 | 3.8 | 10.99 | 0 | 0 | 67/78 | 171 | 0 | 9.68 | 0.08 | -1.23 | 0 |
| sqlite_vec | 1 | qC06 | 9/12 | 2045 | 103 | - | - | 1766.6 | 0.99 | 97 | 64 | 74/88 | 623 | 0 | 0.95 | 0.02 | -0.03 | 10 |
| sqlite_vec | 2 | qC14 | 9/12 | 1766 | 103 | - | - | 1584.3 | 0.99 | 29 | 14 | 72/76 | 301 | 0 | 1.02 | 0.03 | 0.06 | 10 |
| sqlite_vec | 3 | qC22 | 9/12 | 2309 | 152 | - | - | 1862.1 | 0.99 | 178 | 41 | 72/66 | 201 | 0 | 1.04 | 0.03 | 0.08 | 0 |
| ladybug | 1 | qC06 | 11/12 | 18714 | 17471 | 338 | 17132 | 129.5 | 11.02 | 329 | 153 | 71/89 | 643 | 0 | 11.02 | 0.67 | 0.67 | 10 |
| ladybug | 2 | qC14 | 11/12 | 7639 | 6983 | 338 | 6645 | 93.0 | 10.51 | 340 | 151 | 71/88 | 80 | 0 | 10.51 | 0.34 | 0.34 | 10 |
| ladybug | 3 | qC22 | 11/12 | 7637 | 6092 | 375 | 5716 | 156.7 | 9.14 | 344 | 115 | 68/84 | 10 | 0 | 9.15 | 0.22 | 0.24 | 0 |

## 1b. Per-cell table (multipass overlay rows, a second build of the same cell)

| backend | rep | stage | wall s | build s | cpu cores | thr ms/s | thr ev/s | T start/end | gate s | bk s | busy 0-11 | busy 12-19 | outside |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| arangodb | 1 | qC06 | 4070 | 3973 | 6.36 | 306 | 148 | 72/89 | 532 | 0 | 6.35 | 0.14 | 0.12 |
| arangodb | 2 | qC14 | 3077 | 3013 | 4.97 | 192 | 88 | 70/80 | 301 | 0 | 5.03 | 0.12 | 0.19 |
| arangodb | 3 | qC22 | 4046 | 3896 | 4.38 | 300 | 104 | 67/88 | 0 | 0 | 4.46 | 0.12 | 0.20 |
| pgvector | 1 | qC06 | 3928 | 3888 | 11.58 | 95 | 58 | 71/89 | 632 | 271 | 11.06 | 0.50 | -0.02 |
| pgvector | 2 | qC14 | 1902 | 1871 | 11.43 | 316 | 148 | 70/89 | 552 | 0 | 11.04 | 0.34 | -0.04 |
| pgvector | 3 | qC22 | 1791 | 1759 | 10.95 | 464 | 94 | 72/90 | 40 | 0 | 10.68 | 0.34 | 0.07 |
| mongodb | 1 | qC06 | 3715 | 3507 | 11.04 | 56 | 39 | 73/90 | 582 | 0 | 10.92 | 0.65 | 0.53 |
| mongodb | 2 | qC14 | 1961 | 1893 | 10.52 | 394 | 158 | 74/91 | 251 | 0 | 10.28 | 0.39 | 0.15 |
| mongodb | 3 | qC22 | 1786 | 1652 | 10.13 | 428 | 85 | 72/89 | 50 | 0 | 10.08 | 0.39 | 0.35 |
| duckdb_vss | 1 | qC06 | 3086 | 3026 | 11.63 | 86 | 53 | 72/89 | 632 | 0 | 10.93 | 0.48 | -0.22 |
| duckdb_vss | 2 | qC14 | 1581 | 1555 | 11.56 | 339 | 152 | 71/78 | 261 | 0 | 10.53 | 0.29 | -0.74 |
| duckdb_vss | 3 | qC22 | 1686 | 1630 | 11.29 | 486 | 104 | 74/89 | 20 | 258? | 10.70 | 0.33 | -0.26 |
| sqlite_vec | 1 | qC06 | 12436 | 103 | 1.00 | 72 | 49 | 70/88 | 542 | 0 | 1.09 | 0.03 | 0.13 |
| sqlite_vec | 2 | qC14 | 8444 | 102 | 1.00 | 44 | 22 | 70/90 | 60 | 162 | 1.06 | 0.03 | 0.09 |
| sqlite_vec | 3 | qC22 | 12635 | 137 | 1.00 | 261 | 65 | 66/72 | 0 | 264? | 1.13 | 0.03 | 0.16 |
| ladybug | 1 | qC06 | 18165 | 17198 | 11.15 | 209 | 120 | 71/90 | 542 | 0 | 11.16 | 0.68 | 0.68 |
| ladybug | 2 | qC14 | 6677 | 6157 | 10.65 | 366 | 201 | 70/89 | 200 | 0 | 10.56 | 0.27 | 0.18 |
| ladybug | 3 | qC22 | - | - | - | - | - | - | - | - | - | - | - |

## 2. Ratios against rep 1, by phase (main rows)

| backend | build r2/r1 | build r3/r1 | ingest r2/r1 | ingest r3/r1 | index r2/r1 | index r3/r1 | cpu-s r2/r1 | cpu-s r3/r1 | p50 r2/r1 | p50 r3/r1 | mp build r2/r1 | mp build r3/r1 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| arangodb | 0.75 | 0.74 | 0.97 | 1.45 | 0.61 | 0.32 | 0.63 | 0.39 | 0.77 | 0.95 | 0.76 | 0.98 |
| pgvector | 0.54 | 0.29 | 1.01 | 1.53 | 0.53 | 0.28 | 0.53 | 0.28 | 0.64 | 0.66 | 0.48 | 0.45 |
| mongodb | 0.49 | 0.32 | 1.01 | 1.29 | 0.45 | 0.25 | 0.46 | 0.26 | 0.88 | 0.38 | 0.54 | 0.47 |
| duckdb_vss | 0.48 | 0.33 | 1.01 | 1.65 | 0.48 | 0.32 | 0.48 | 0.32 | 0.67 | 0.70 | 0.51 | 0.54 |
| sqlite_vec | 1.00 | 1.47 | - | - | - | - | 0.86 | 1.12 | 0.90 | 1.05 | 0.99 | 1.33 |
| ladybug | 0.40 | 0.35 | 1.00 | 1.11 | 0.39 | 0.33 | 0.39 | 0.34 | 0.72 | 1.21 | 0.36 | - |

Where the rep-1 excess over rep 2 sits (seconds, rep 1 minus rep 2): arangodb build 844 = index 807 + ingest 38; pgvector build 1704 = index 1704 + ingest -0; mongodb build 1688 = index 1684 + ingest -1; duckdb_vss build 1545 = index 1545 + ingest -0; ladybug build 10487 = index 10487 + ingest 0

## 3. Hypothesis (a): thermal throttling

Spearman rank correlation, over the 5 multi-threaded backends x 3 reps (n = 15, main rows) and over the 5 x up to 3 multipass rows, between a cell's slowdown (its build_s over the smallest build_s of the same backend and kind) and each candidate. A throttle explanation needs a clear positive correlation with the throttle measures.

| set | measure | rho | n |
|---|---|---|---|
| main | thr ms/s | 0.25 | 15 |
| main | thr ev/s | 0.41 | 15 |
| main | T end | 0.74 | 15 |
| main | T start | -0.01 | 15 |
| main | gate wait s | 0.68 | 15 |
| main | busy 0-11 | 0.77 | 15 |
| main | busy 12-19 | 0.87 | 15 |
| main | outside cores | 0.32 | 15 |
| main | rep number | -0.90 | 15 |
| mp | thr ms/s | -0.67 | 14 |
| mp | thr ev/s | -0.33 | 14 |
| mp | T end | 0.38 | 14 |
| mp | T start | 0.14 | 14 |
| mp | gate wait s | 0.62 | 14 |
| mp | busy 0-11 | 0.52 | 14 |
| mp | busy 12-19 | 0.60 | 14 |
| mp | outside cores | 0.22 | 14 |
| mp | rep number | -0.73 | 14 |

Throttle rate per rep, medians over the 5 multi-threaded backends (main rows): rep 1: thr ms/s 198, thr ev/s 105, T end 88, build 3325 s; rep 2: thr ms/s 340, thr ev/s 151, T end 87, build 1986 s; rep 3: thr ms/s 29, thr ev/s 10, T end 81, build 1084 s

Control, single-threaded build (sqlite_vec, main): rep 1 build 103.2 s, T end 88, thr ms/s 97, dma 10; rep 2 build 103.4 s, T end 76, thr ms/s 29, dma 10; rep 3 build 152.0 s, T end 66, thr ms/s 178, dma 0

Kernel throttle journal lines ('above threshold') inside each cell window (the journal copy starts 10-29T10:24 UTC, after qC06's first 14 h): qC06: 514; qC14: 902; qC22: 278

## 4. Hypothesis (b): cold page cache / first touch of the dataset

- dataset file on the mini: deep_base.npy 3836160128 bytes, mtime 2026-07-18 23:36:59.851469562 (before every rep; no file change between reps; sha256 not computed, it would read 3.8 GB on the benchmark host)
- drop-caches lines in the full STATUS.txt, 2026-10 and 2026-11 (grep result in inputs/STATUS_dropcache_grep.txt): 0; the kernel-keyword journal pull of the three stage windows also lists none (windows.txt)

| backend | rep | io_load_read MiB (cgroup) | io_read_sum MiB | ingest s | sar nvme read GB in cell | sar pgpgin MB/s | majflt/s | cache GB at cell start | cache GB mean | free min GB | direct reclaim scand/s | kswapd scank/s | swap max MB | iowait % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| arangodb | 1 | 15.0 | 15.5 | 1233 | 0.0 | 0.0 | 0.00 | 21.9 | 27.2 | 14.0 | 0.0 | 0.0 | 19 | 0.08 |
| arangodb | 2 | 0.0 | 0.0 | 1196 | 0.0 | 0.0 | 0.00 | 21.5 | 25.8 | 15.2 | 0.0 | 0.0 | 13 | 0.11 |
| arangodb | 3 | 15.1 | 18.2 | 1785 | 0.0 | 0.4 | 0.04 | 31.9 | 33.6 | 10.6 | 0.8 | 775.8 | 14 | 0.20 |
| pgvector | 1 | 0.2 | 160.0 | 29 | 0.0 | 0.0 | 0.05 | 48.5 | 46.5 | 3.0 | 0.2 | 271.6 | 19 | 0.03 |
| pgvector | 2 | 0.2 | 464.7 | 30 | 0.0 | 0.0 | 0.00 | 47.0 | 46.3 | 3.4 | 0.0 | 77.0 | 13 | 0.03 |
| pgvector | 3 | 2.6 | 810.5 | 45 | 0.3 | 0.3 | 0.01 | 50.6 | 47.2 | 0.5 | 0.0 | 1840.4 | 14 | 0.12 |
| mongodb | 1 | 42.6 | 143.4 | 211 | 0.0 | 0.0 | 0.02 | 16.4 | 25.9 | 4.4 | 0.0 | 0.0 | 19 | 0.24 |
| mongodb | 2 | 7.9 | 154.1 | 212 | 0.0 | 0.0 | 0.06 | 30.0 | 28.6 | 4.7 | 0.0 | 0.0 | 14 | 0.27 |
| mongodb | 3 | 6.9 | 123.4 | 272 | 0.1 | 0.1 | 0.13 | 27.9 | 19.1 | 5.8 | 0.0 | 0.0 | 14 | 0.46 |
| duckdb_vss | 1 | 2.1 | 4.1 | 34 | 0.0 | 0.0 | 0.01 | 15.0 | 14.9 | 18.4 | 0.0 | 0.0 | 19 | 0.02 |
| duckdb_vss | 2 | 10.6 | 12.3 | 35 | 0.0 | 0.0 | 0.06 | 14.5 | 13.8 | 21.9 | 0.0 | 0.0 | 14 | 0.03 |
| duckdb_vss | 3 | 12.3 | 14.9 | 57 | 0.0 | 0.0 | 0.10 | 13.0 | 11.2 | 24.6 | 0.0 | 0.0 | 14 | 0.03 |
| sqlite_vec | 1 | 0.2 | 0.3 | - | 0.0 | 0.0 | 0.00 | 15.6 | 14.7 | 36.3 | 0.0 | 0.0 | 19 | 0.04 |
| sqlite_vec | 2 | 0.1 | 0.1 | - | 0.0 | 0.0 | 0.00 | 15.1 | 15.1 | 36.7 | 0.0 | 0.0 | 14 | 0.05 |
| sqlite_vec | 3 | 0.2 | 0.2 | - | 0.0 | 0.0 | 0.00 | 13.6 | 13.6 | 37.8 | 0.0 | 0.0 | 14 | 0.06 |
| ladybug | 1 | 9.6 | 9.6 | 338 | 0.0 | 0.0 | 0.00 | 16.0 | 16.1 | 19.5 | 0.0 | 0.0 | 19 | 0.02 |
| ladybug | 2 | 9.7 | 9.7 | 338 | 0.3 | 0.0 | 0.01 | 16.2 | 16.5 | 18.8 | 0.0 | 0.0 | 14 | 0.02 |
| ladybug | 3 | 9.7 | 9.7 | 375 | 0.0 | 0.0 | 0.01 | 14.4 | 14.5 | 20.7 | 0.0 | 0.0 | 14 | 0.03 |

Dataset size 3836160128 bytes = 3658 MiB; a cold first read inside a cell's cgroup would show at least that in io_load_read_mib.

## 5. Hypothesis (c): concurrent host load

Backup runs (user journal of backup-repos.service, laptop pull to the mini's HDD; `?` = no end line in the journal copy):

| start (UTC) | end | wall s | overlaps cells |
|---|---|---|---|
| 10-29T00:00 | 10-29T00:05 | 271 | pgvector r1 mp |
| 10-30T00:00 | 10-30T00:05 | 264 | - |
| 10-31T00:00 | 10-31T00:06 | 355 | - |
| 11-01T00:00 | 11-01T00:03 | 162 | sqlite_vec r2 mp |
| 11-02T00:00 | 11-02T00:05 | 298 | - |
| 11-02T04:00 | 11-02T04:04 | 188 | - |
| 11-02T08:00 | 11-02T08:04? | 264 | - |
| 11-02T12:00 | 11-02T12:04? | 264 | - |
| 11-02T16:00 | 11-02T16:04? | 264 | - |
| 11-02T20:00 | 11-02T20:04? | 264 | - |
| 11-03T00:00 | 11-03T00:04 | 244 | arangodb r3 main |
| 11-03T04:00 | 11-03T04:04? | 264 | duckdb_vss r3 mp |
| 11-03T08:00 | 11-03T08:04? | 264 | sqlite_vec r3 mp |

Backup seconds inside the cell windows, main + mp rows, summed per rep: rep 1: 271 s of 80622 s; rep 2: 162 s of 41331 s; rep 3: 766 s of 38353 s

CPU use outside the cell's containers (sar busy cores on all 20 CPUs minus cgroup cores), median per rep over the main cells: rep 1: 0.16 cores (max 0.67); rep 2: -0.10 cores (max 0.34); rep 3: -0.14 cores (max 0.24)

Busy cores on the E-cores 12-19 (outside the cell cpuset), median per rep: rep 1: 0.42; rep 2: 0.28; rep 3: 0.09

## 5b. Where the extra CPU went (sar, cpus 0-11)

| backend | rep | build s | cgroup cpu cores | sar busy 0-11 | system share of busy 0-11 | load avg 1 | blocked max |
|---|---|---|---|---|---|---|---|
| arangodb | 1 | 3325 | 6.51 | 6.48 | 0.358 | 8.49 | 0 |
| arangodb | 2 | 2481 | 5.60 | 5.58 | 0.316 | 6.85 | 0 |
| arangodb | 3 | 2449 | 3.30 | 3.36 | 0.244 | 3.28 | 1 |
| pgvector | 1 | 3690 | 11.57 | 11.35 | 0.015 | 12.03 | 0 |
| pgvector | 2 | 1986 | 11.41 | 10.79 | 0.019 | 11.65 | 0 |
| pgvector | 3 | 1084 | 10.67 | 10.01 | 0.020 | 9.72 | 0 |
| mongodb | 1 | 3311 | 11.15 | 10.79 | 0.016 | 19.06 | 0 |
| mongodb | 2 | 1623 | 10.42 | 9.41 | 0.014 | 20.36 | 0 |
| mongodb | 3 | 1049 | 9.06 | 8.55 | 0.013 | 14.28 | 0 |
| duckdb_vss | 1 | 2995 | 11.61 | 11.47 | 0.006 | 12.19 | 0 |
| duckdb_vss | 2 | 1451 | 11.45 | 10.32 | 0.003 | 9.50 | 1 |
| duckdb_vss | 3 | 994 | 10.99 | 9.68 | 0.003 | 8.41 | 1 |
| sqlite_vec | 1 | 103 | 0.99 | 0.95 | 0.493 | 0.86 | 0 |
| sqlite_vec | 2 | 103 | 0.99 | 1.02 | 0.496 | 1.11 | 0 |
| sqlite_vec | 3 | 152 | 0.99 | 1.04 | 0.472 | 1.08 | 0 |
| ladybug | 1 | 17471 | 11.02 | 11.02 | 0.008 | 11.59 | 0 |
| ladybug | 2 | 6983 | 10.51 | 10.51 | 0.012 | 10.85 | 1 |
| ladybug | 3 | 6092 | 9.14 | 9.15 | 0.018 | 9.84 | 0 |

## 6. Hypothesis (d): configuration of these cells, rep 1 vs 2 vs 3

Fields that differ between rep 1, 2 and 3 of the same backend (everything listed in the script's CFG/MANI lists, every runner_env key, every image digest). Fields not listed here were identical for all six backends.

| backend | field | rep 1 | rep 2 | rep 3 |
|---|---|---|---|---|
| arangodb | row.mem_probe_phases | load,index_build,warmup | load,index_build,warmup,queries,idle | load,index_build,warmup,queries,idle |
| arangodb | row.cpu_dma_latency_us | 10 | 10 | 0 |
| arangodb | runner_env.BENCH_CPU_DMA_LATENCY_US | 10 | 10 | None |
| arangodb | runner_env.BENCH_PRECELL_GATE_TEMP_C | 70.0 | 66.0 | 70.0 |
| arangodb | runner_env.BENCH_PRECELL_GATE_WAIT_S | 241 | 0 | 171 |
| arangodb | image dbbench:client | a386fbb262b1 | 45bf40141038 | d3d9c41f89b4 |
| pgvector | row.mem_probe_phases | load,index_build,warmup | load,index_build,warmup,queries,idle | load,index_build,warmup,queries,idle |
| pgvector | row.cpu_dma_latency_us | 10 | 10 | 0 |
| pgvector | runner_env.BENCH_CPU_DMA_LATENCY_US | 10 | 10 | None |
| pgvector | runner_env.BENCH_PRECELL_GATE_TEMP_C | 70.0 | 67.0 | 70.0 |
| pgvector | runner_env.BENCH_PRECELL_GATE_WAIT_S | 511 | 462 | 261 |
| pgvector | image dbbench:client | a386fbb262b1 | 45bf40141038 | d3d9c41f89b4 |
| mongodb | row.mem_probe_phases | load,index_build,warmup | load,index_build,warmup,queries,idle | load,index_build,warmup,queries,idle |
| mongodb | row.cpu_dma_latency_us | 10 | 10 | 0 |
| mongodb | runner_env.BENCH_CPU_DMA_LATENCY_US | 10 | 10 | None |
| mongodb | runner_env.BENCH_PRECELL_GATE_TEMP_C | 70.0 | 68.0 | 70.0 |
| mongodb | runner_env.BENCH_PRECELL_GATE_WAIT_S | 602 | 672 | 121 |
| mongodb | image dbbench:client | a386fbb262b1 | 45bf40141038 | d3d9c41f89b4 |
| mongodb | image dbbench:mongo-search | 4874d3952d65 | 370c178aa230 | 5c89c4660793 |
| duckdb_vss | row.mem_probe_phases | load,index_build,warmup | load,index_build,warmup,queries,idle | load,index_build,warmup,queries,idle |
| duckdb_vss | row.cpu_dma_latency_us | 10 | 10 | 0 |
| duckdb_vss | runner_env.BENCH_CPU_DMA_LATENCY_US | 10 | 10 | None |
| duckdb_vss | runner_env.BENCH_PRECELL_GATE_TEMP_C | 70.0 | 70.0 | 68.0 |
| duckdb_vss | runner_env.BENCH_PRECELL_GATE_WAIT_S | 672 | 101 | 171 |
| duckdb_vss | image dbbench:dense | bf593c4dc4fb | 49100d8073c2 | 130f141a7b44 |
| sqlite_vec | row.mem_probe_phases | load,index_build,warmup | load,index_build,warmup,queries,idle | load,index_build,warmup,queries,idle |
| sqlite_vec | row.cpu_dma_latency_us | 10 | 10 | 0 |
| sqlite_vec | runner_env.BENCH_CPU_DMA_LATENCY_US | 10 | 10 | None |
| sqlite_vec | runner_env.BENCH_PRECELL_GATE_WAIT_S | 623 | 301 | 201 |
| sqlite_vec | image dbbench:dense | bf593c4dc4fb | 49100d8073c2 | 130f141a7b44 |
| ladybug | row.mem_probe_phases | load,index_build,warmup | load,index_build,warmup,queries,idle | load,index_build,warmup,queries,idle |
| ladybug | row.cpu_dma_latency_us | 10 | 10 | 0 |
| ladybug | runner_env.BENCH_CPU_DMA_LATENCY_US | 10 | 10 | None |
| ladybug | runner_env.BENCH_PRECELL_GATE_TEMP_C | 70.0 | 70.0 | 66.0 |
| ladybug | runner_env.BENCH_PRECELL_GATE_WAIT_S | 643 | 80 | 10 |
| ladybug | image dbbench:client | a386fbb262b1 | 45bf40141038 | d3d9c41f89b4 |

Row fields identical in all six backends: cpuset, mem_cap, client_mem_cap, server_mem_cap, server_cpuset, server_cmd, server_image, durability_class, n_docs, dims, k, n_queries, m, ef_construction, hnsw_M, quantization, ivf_nlists, ivf_resolved_nlists, backend_version, engine_version, harness_arcadedb_version, image, jpype_version, server_shm_size, topology, mem_split, producer, dense_id_index, instrument, engine_commit, tier, workload, bench_host

Index-build parameters that the harness set per cell (rows): arangodb: m=32,efc=100,nlists=12643/m=32,efc=100,nlists=12643/m=32,efc=100,nlists=12643; pgvector: m=32,efc=100,nlists=None/m=32,efc=100,nlists=None/m=32,efc=100,nlists=None; mongodb: m=32,efc=100,nlists=None/m=32,efc=100,nlists=None/m=32,efc=100,nlists=None; duckdb_vss: m=32,efc=100,nlists=None/m=32,efc=100,nlists=None/m=32,efc=100,nlists=None; ladybug: m=32,efc=100,nlists=None/m=32,efc=100,nlists=None/m=32,efc=100,nlists=None

## 7. Order inside the stage, and the hot start of rep 1

| rep | cell order (main then mp, as run) | gate waits s | T at gate end |
|---|---|---|---|
| 1 | arangodb, arangodb*, pgvector, pgvector*, mongodb, mongodb*, duckdb_vss, duckdb_vss*, sqlite_vec, sqlite_vec*, ladybug, ladybug* | 241, 532, 511, 632, 602, 582, 672, 632, 623, 542, 643, 542 | 70 (gate) |
| 2 | arangodb, arangodb*, pgvector, pgvector*, mongodb, mongodb*, duckdb_vss, duckdb_vss*, sqlite_vec, sqlite_vec*, ladybug, ladybug* | 0, 301, 462, 552, 672, 251, 101, 261, 301, 60, 80, 200 | 70 (gate) |
| 3 | arangodb, arangodb*, pgvector, pgvector*, mongodb, mongodb*, duckdb_vss, duckdb_vss*, sqlite_vec, sqlite_vec*, ladybug, ladybug* | 171, 0, 261, 40, 121, 50, 171, 20, 201, 0, 10, 190 | 70 (gate) |

(`*` = multipass overlay cell.) Gate waits, median over the cells of each stage: qC06: 592 s; qC14: 256 s; qC22: 86 s

Row temperature at the END of each cell (C), median over all cells: rep 1: 89 (n 12); rep 2: 88 (n 12); rep 3: 84 (n 11)

## 8. Same-rep repeatability (main build vs mp build, same cell, same stage)

| backend | rep | main build s | mp build s | mp / main |
|---|---|---|---|---|
| arangodb | 1 | 3325 | 3973 | 1.19 |
| arangodb | 2 | 2481 | 3013 | 1.21 |
| arangodb | 3 | 2449 | 3896 | 1.59 |
| pgvector | 1 | 3690 | 3888 | 1.05 |
| pgvector | 2 | 1986 | 1871 | 0.94 |
| pgvector | 3 | 1084 | 1759 | 1.62 |
| mongodb | 1 | 3311 | 3507 | 1.06 |
| mongodb | 2 | 1623 | 1893 | 1.17 |
| mongodb | 3 | 1049 | 1652 | 1.57 |
| duckdb_vss | 1 | 2995 | 3026 | 1.01 |
| duckdb_vss | 2 | 1451 | 1555 | 1.07 |
| duckdb_vss | 3 | 994 | 1630 | 1.64 |
| sqlite_vec | 1 | 103 | 103 | 1.00 |
| sqlite_vec | 2 | 103 | 102 | 0.99 |
| sqlite_vec | 3 | 152 | 137 | 0.90 |
| ladybug | 1 | 17471 | 17198 | 0.98 |
| ladybug | 2 | 6983 | 6157 | 0.88 |

## 9. P-core clock during the cells (mini-wear sampler `samples.csv`, one sample per 5 min; exists only from the start of rep 3's era)

- samples with a P-core clock: 386, from 11-02T05:18 to 11-03T12:55 UTC; qC06 (rep 1) and qC14 (rep 2) cells end before the first one: True
- busy samples (P-core util >= 50 %): 77; clock values seen (MHz: count): 200: 18, 700: 1, 1200: 1, 1800: 1, 2000: 2, 2100: 5, 2200: 2, 2300: 2, 2400: 1, 2500: 44

| backend | kind | build s | busy samples | mean P MHz | share of busy samples below 2500 MHz | min MHz | mean pkg C | expected slowdown 2500/mean MHz | observed build / fastest build of this backend in rep 3 |
|---|---|---|---|---|---|---|---|---|---|
| arangodb | main | 2449 | 2 | 2500 | 0 % | 2500 | 86.0 | 1.00 | 1.00 |
| arangodb | mp | 3896 | 5 | 1440 | 80 % | 200 | 89.2 | 1.74 | 1.59 |
| pgvector | main | 1084 | 3 | 2500 | 0 % | 2500 | 87.3 | 1.00 | 1.00 |
| pgvector | mp | 1759 | 5 | 1360 | 80 % | 200 | 89.8 | 1.84 | 1.62 |
| mongodb | main | 1049 | 2 | 2500 | 0 % | 2500 | 87.0 | 1.00 | 1.00 |
| mongodb | mp | 1652 | 5 | 1120 | 60 % | 200 | 86.0 | 2.23 | 1.57 |
| duckdb_vss | main | 994 | 2 | 2500 | 0 % | 2500 | 81.0 | 1.00 | 1.00 |
| duckdb_vss | mp | 1630 | 5 | 1520 | 60 % | 200 | 88.4 | 1.64 | 1.64 |
| ladybug | main | 6092 | 19 | 2058 | 42 % | 200 | 87.5 | 1.21 | 1.00 |

Spearman rho between build_s and (minus) mean busy P-core clock over the rep-3 multi-threaded cells: 0.44 (n = 9). Sampling is every 5 min, so a cell of 1000 s has about 3 busy samples: this is a coarse view.

## 10. What rep 1's slowness implies, and how fast the box cooled

Implied mean P-core clock = 2500 MHz x (fastest build of the backend over all its main and mp cells) / (this build). This assumes build time is proportional to 1/clock and that the fastest cell ran at 2500 MHz; section 9 supports that for rep 3 (main cells all at 2500 MHz), and for ladybug the fastest cell was itself below 2500 MHz in 42 % of busy samples, so its numbers are upper bounds on the clock.

| backend | rep 1 main | rep 1 mp | rep 2 main | rep 2 mp | rep 3 main | rep 3 mp |
|---|---|---|---|---|---|---|
| arangodb | 1842 | 1541 | 2468 | 2033 | 2500 | 1572 |
| pgvector | 735 | 697 | 1365 | 1449 | 2500 | 1541 |
| mongodb | 792 | 748 | 1616 | 1385 | 2500 | 1588 |
| duckdb_vss | 830 | 821 | 1714 | 1599 | 2500 | 1525 |
| ladybug | 872 | 886 | 2181 | 2473 | 2500 | - |

Cool-down rate seen by the pre-cell gate: (package C when the gate began waiting - 70 C) / wait s, in C per minute, for waits of at least 60 s. A slower fall for the same start temperature means worse heat removal (fan, dust, ambient). Median over cells per stage:

| stage | cells with a wait >= 60 s | median begin C | median wait s | median C/min | min C/min | max C/min |
|---|---|---|---|---|---|---|
| qC06 | 12 | 88 | 592 | 1.86 | 1.61 | 2.47 |
| qC14 | 11 | 87 | 261 | 3.91 | 1.30 | 15.00 |
| qC22 | 6 | 88 | 180 | 5.84 | 4.14 | 9.92 |

Same, only gates that began at 86 to 91 C (equal start temperature): qC06: n 11, median wait 602 s, median 1.89 C/min; qC14: n 6, median wait 226 s, median 5.09 C/min; qC22: n 5, median wait 171 s, median 6.32 C/min

## 11. Pre-cell gate waits of ALL stages per UTC day (mini-wear `daily.jsonl`, written from the TEMP GATE lines of STATUS.txt)

A wait is the time for the package to fall from the previous cell's end temperature to 70 C. Days of the dense large-tier stages: qC06 2026-10-28 and 29, qC14 2026-10-31 and 11-01, qC22 2026-11-02 and 11-03.

| day | gate waits n | median s | p90 s | max s |
|---|---|---|---|---|
| 2026-10-26 | 23 | 322 | 452 | 481 |
| 2026-10-27 | 91 | 291 | 532 | 643 |
| 2026-10-28 | 25 | 502 | 562 | 632 |
| 2026-10-29 | 11 | 602 | 672 | 743 |
| 2026-10-30 | 29 | 301 | 392 | 472 |
| 2026-10-31 | 106 | 60 | 361 | 672 |
| 2026-11-01 | 26 | 120 | 312 | 462 |
| 2026-11-02 | 100 | 51 | 250 | 492 |

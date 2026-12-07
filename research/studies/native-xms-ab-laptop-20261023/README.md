<!-- REMOVE WHEN: the native default heap settings are decided (DECISIONS) and the stage A table and the stage B figures are in the report. No number in this folder goes into public docs before stage B is scored. -->
# Native default heap settings: a two-stage search (2026-10-23)

Question for the user's decision (`bindings/python/src/arcadedb_embedded/jvm.py` docstring leaves `-Xms` unset on purpose, to keep a Python process small): on the NATIVE build, what do other heap settings cost in memory and buy in time, on small and on large data, and which default is best?
Background: `../gc-survivors-20261023/README.md` ("Why native's eden is 48 MB") and oracle/graal#14758. GraalVM CE Adaptive2 starts with a 128 MB heap, young 64 MB, eden 48 MB, and never grows it in these loads; `-Xms8g` cut the 3M-doc load's young GCs 652 -> 16 (untimed, one run).
Our native wheel passes NO heap args: `_native/lib.py` forwards only `ARCADEDB_NATIVE_ISOLATE_ARGS`, so GraalVM's defaults apply (max heap 80% of RAM = about 24.9 GB here, initial heap 128 MB). The JVM wheel uses G1 with `-XX:MaxRAMPercentage=50` and no `-Xms`.

## Pins
Native: published wheel `arcadedb-embedded-native` 26.10.2.dev1, `~/build-scratch/native-inline-ab/wheels/dev1/arcadedb_embedded_native-26.10.2.dev1-py3-none-manylinux_2_34_x86_64.whl`, sha256 `b9a486957bb578f1fcaf84671eb764048829f7d588d9b5d0271652029b7c2da6` (checked at every start; unzipped to `~/build-scratch/native-xms-ab-laptop-work/nat`; `alias/sitecustomize.py` lets the unchanged `probe.py` import it). Python 3.12.13 (repo `.venv`), numpy 2.5.0. `SHA256SUMS` pins `probe.py`, `large.py`, `gcsum.py`, the alias. JVM reference (stage A only): `arcadedb-embedded==26.10.2.post1` from PyPI through uv (falls back to the local 26.10.2 wheel and says so in `stage-a/jvm-warmup.txt`), JPype1 1.7.1.

## Workloads (the same five in both stages)
- Small data: `probe.py` of `../native-ab-laptop-20261022` (cold, oltp, sql with 1M-row load, graph; about 70 s per arm) plus one figure `rss_open_<workload>_mib` (RSS right after `create_database`); peak RSS is its `peak_rss_<workload>_mib`.
- Large data: `large.py` = the docs and graph phases of `../native-alloc-20261022/scale_probe_dg.py` at TWICE the gc-split scale: 6M docs (unique index), 2M vertices + 6M edges in one GraphBatch, one client thread. Figures `large_docs_ms`, `large_graph_ms`, `large_total_ms`, `rss_open_large_mib`, `rss_after_docs_large_mib`, `peak_rss_large_mib`, `rss_end_large_mib`. Measured in the 3-arm dry run (cores 14,15): 3.6-5.5 min per run.

## STAGE A (untimed, narrows the grid): `stage_a.sh`
One run per (arm, workload), GC logging on (native `-XX:+PrintGC -XX:+VerboseGC`, JVM `-Xlog:gc`); cores 14,15, through `quiet_build.sh` (NEED_GB=14, JOB_MEM_GB=16), never beside a timed round (`chain.sh` runs it after the timed savepoint study). Output `stage-a/<arm>.<workload>.txt` (RESULT lines + `GCSUM`), `arms.tsv`, `table.md`, `candidates.txt`.
Arms (M80 = 80% and M50 = 50% of MemTotal in MiB, written as explicit `-Xmx`):
| arm | args |
|---|---|
| d80 (the DEFAULT) | `-Xmx M80` |
| n256m80, n512m80, n1024m80, n2048m80 | `-Xmx M80 -Xms 256m / 512m / 1g / 2g` |
| d50 | `-Xmx M50` |
| n256m50 ... n2048m50 | `-Xmx M50 -Xms 256m / 512m / 1g / 2g` |
| nmax50 | `-Xmx M50 -Xms M50` (Xms = max) |
| y256m50, y512m50, y1024m50 | `-Xmx M50 -Xmn 256m / 512m / 1g` (young generation fixed, no `-Xms`; added 2026-10-23) |
| y512x512m50 | `-Xmx M50 -Xmn512m -Xms512m` (added 2026-10-23) |
| jdef (JVM wheel, G1) | `-Xmx M50 -Xms MS64` (its defaults: 50% max, initial 1/64 of RAM) |
| jmax50 (JVM wheel) | `-Xmx M50 -Xms M50` |
NOT run: Xms = max at 80% (a 24.9 GB heap, over the job's 16 GB hard cap); said here, not hidden. Why explicit flags for the defaults: `quiet_build` runs the job in a systemd scope with `MemoryMax=16G` and GraalVM/the JVM read that as the machine's RAM (smoke: the unflagged native default showed max_heap 13.7e9 = 80% of 16 GiB, not 80% of 31 GB), so the defaults would not be the laptop's real defaults.
Figures per run: wall of the phases (untimed, indicative only), young GCs, copied bytes (native: Survivor after + Old growth per young GC), pause seconds, GC share (pause / process wall), eden proxy (MB allocated between two collections; mean, max), peak RSS, RSS after open, RSS at the end (`rss_end_large_mib`; the small workloads end at their peak RSS line). JVM G1: pause counts and shares, eden proxy; no copied figure.

### Selection rule (written BEFORE any stage A run; not changed afterwards; implemented in `select.py`)
- default arm = d80. best = the lowest large-workload GC time (young + full pause seconds) over all native arms.
- An arm is a CANDIDATE when it sets `-Xms` (native only) and (1) its large-workload GC time <= 1.20 x best; (2) for each small workload (cold, oltp, sql, graph) its peak RSS <= 1.25 x the default arm's; (3) for each of the five workloads its RSS after open <= the default arm's + 64 MiB.
- Rank candidates by the smallest `-Xms` (ties: lower large GC time). Stage B carries the default A plus the top 2 candidates (B, C). Fewer than two: fewer arms; none: `candidates.txt` holds `NONE` and stage B does not run.
- 2026-10-23 (before any stage A run): the `-Xmn` arms above were added to the candidate set. Criteria 1-3 and the ranking are unchanged; only the test "sets `-Xms`" became "sets `-Xms` or `-Xmn`", and the rank key of an arm is max(`-Xms`, `-Xmn`) (the memory fixed up front; for y512x512m50 that is 512). `best` is still taken over all native arms, so it now includes them. Why: `-Xmn` may fix the eden size without committing the whole heap up front the way `-Xms` = max does (a Python library should stay small), and a `-Xmn2730m` run in `../gc-survivors-20261023/README.md` did 8 young GCs in the docs phase. `arms.tsv` got a sixth column `xmn_mb`; `select.py` and `stage_a.sh` were changed atomically while nothing ran (stage A had not started: no `stage-a/`, no process).
- JVM wheel: if jdef shows the same small-young-generation pattern as native (young GC count and GC share on the large workload comparable to d80, eden proxy stuck near its start), that is reported to the coordinator and a JVM arm is added to stage B by hand; otherwise the JVM default stands.

## STAGE B (timed, ab.py): `run_ab.sh`
A = default (no isolate args), B and C = the candidates (`stage-a/candidates.txt`). Template `../native-ab-laptop-20261022/run_ab.sh`: `night_lib.sh` (`night_take`/`night_release` per UNIT = one workload for all arms, `night_gate` before every process), ABBA generalised (arm order inside a unit = permutation of A B C, rotated by round and workload; round 0 dropped), `tools/ab.py --noise ~/build-scratch/laptop_noise.jsonl` per figure and pair (`fig-BvA-*`, `fig-CvA-*`, `fig-CvB-*`; ratio = second/first, < 1 = the candidate is lower = better), cores 6,7, `NIGHT_DEADLINE` tomorrow 01:30 KST (stored in `ab/deadline`; exit 75 at the deadline, finished runs are skipped on the next start), rounds 0..12 then +2 until every BvA and CvA figure has >= 10 clean pairs, cap 20 (`MAXR`).
Figures: wall time per phase (`insert_100k_ms`, `load_1M_ms`, `q_*`, `vertices_100k_ms`, `edges_500k_ms`, `large_docs_ms`, `large_graph_ms`, `large_total_ms`, ...) and, per run, `peak_rss_*_mib`, `rss_open_*_mib`, `rss_end_large_mib` (read inside the timed process, no extra cost). SIDECARS (untimed, same process with `-XX:+PrintGC`, inside the unit's lock hold): GC counts and share in `ab/side/<workload>.<arm>.<k>.gc`; small workloads in rounds < 3, large in rounds < 2.
A run needs `CHECK ok <workload>` or it is left out. Refuses to start until `stage-a/candidates.txt` exists.

## Run and expected length
- `../savepoint-ab-laptop-20261023/waiter.sh DL` (armed 2026-10-23; `waiter.log`) starts the savepoint study and then `chain.sh` here, only after both running laptop studies have ended. `chain.sh` = stage A (through quiet_build) -> `select.py` -> `run_ab.sh`.
- Stage A: 15 native arms x about 7.5 min (cold/oltp/sql/graph ~2.5 min + large 4-5.5 min) + 2 JVM arms: about 2.1-2.3 h (was 1.5-1.7 h before the four -Xmn arms). Stage B with 3 arms: one round about 25 min (large 3 x 4.5 min + gates + small workloads 11 min), so 13 rounds are 5+ h and do not fit before 01:30 if stage A starts after about 18:00. Therefore `queue.txt` lists `native-xms-ab-laptop-20261023 OUT=ab`: the 02:00 night queue resumes stage B (finished runs are skipped) and it finishes on Oct 24-25. Estimates, not measurements, except the large-run times.
- By hand: `cd .notes/bench/repros/native-xms-ab-laptop-20261023 && NIGHT_DEADLINE=$(date -d 'tomorrow 01:30' +%s) ./chain.sh >> run.log 2>&1`.

## How to score
1. Stage A: `python3 select.py stage-a` (already run by `chain.sh`) prints `stage-a/table.md` (all arms, large and small figures, why an arm is not a candidate). Report the table and the two candidates.
2. Stage B: `ab/ab.txt`. Per figure `clean pairs N` (>= 10), median ratio with the 95% interval, VERDICT; a study with a `COLLISION:` line is not reportable. Time figures: BvA < 1 with the interval below 1 = the candidate is faster. Memory figures: the same ratios (> 1 = more memory). Stage B CI target: interval width <= 0.10, else more rounds up to the cap. `ab/side/*.gc` for GC share (median over the sidecar rounds). `bash ../../tools/check_timed_runners.sh` must print OK.

## Dry runs
- 3-arm design (superseded by this two-stage design; `dry-3arm-record/`): small workloads and large (6M/2M/6M) ran on cores 14,15 under quiet_build with `NIGHT_DRY=1`: all CHECK ok, `-Xmx4g` honoured (diag max_heap 4294967296), large A 4.3 min, B 5.5 min, C 3.6 min; stopped after the large timed runs (the design changed).
- Two-stage smoke: see `smoke-a/` (stage A at small scale on cores 14,15, native d80 and n1024m80, JVM jdef, all five workloads, then `select.py`). Stage B was dry-run with the 2-candidate file below.
- Stage B dry run (`dry/`, NIGHT_DRY=1, cores 14,15, a test candidate file with n256m80 and n1024m80, large 1M/300k/1M, sidecars on): round 0 of all five workloads x three arms finished with CHECK ok, sidecars wrote `ab/side/*.gc`, `to_jsonl.py` + ab.py ran on 123 figure files (0 clean pairs, as expected for one round). Smoke of stage A (`smoke-a/`): the G1 log parser, the copied-bytes parser and `select.py` all produced a table; at that small scale the 1g arm failed the RSS rule (oltp 468 MB vs 153 MB default), i.e. the rule can end with few or no candidates.

- 2026-10-24 (before any stage A run): the four `-Xmn` arms (y256m50, y512m50, y1024m50, y512x512m50) were REMOVED again. A direct check (200k inserts, native wheel 26.10.2.dev1, PrintGC) showed `-Xmn512m` leaves eden at 48 MB with 158 young GCs, the same as defaults, while `-Xms512m` gives 192 MB and 44 GCs: on Adaptive2 only the initial heap sets eden. The selection rule is back to its original candidate set (arms that set `-Xms`); the `xmn_mb` column stays in arms.tsv as 0.

## Stage A result (2026-10-24 13:14): no candidate by the pre-registered rule
`stage-a/candidates.txt` = NONE; the table is `stage-a/table.md`. The rule's "best" was nmax50 (-Xms = -Xmx = 15,539 MB, large GC 6.8 s), so criterion (1) (GC <= 1.2 x best = 8.2 s) excluded every moderate arm. n256m80 passed criteria (2) and (3) and failed only (1). Untimed screen, one run per arm: large docs 148.9 s (default) / 129.8 s (-Xms256m) / 123.1 s (-Xms512m) / 68.8 s (JVM default); GC share 30.1 / 24.4 / 18.0 / 4.9 %; small-workload peak RSS oltp 150 / 186 / 271 / 1348 MB.

## Post-hoc stage B (decided 2026-10-24 13:14, AFTER seeing stage A; not the pre-registered path)
Arms: A = default, B = n256m80 (`-Xmx24863m -Xms256m`), C = n512m80 (`-Xmx24863m -Xms512m`, fails RSS criterion 2; reported for the curve only). Candidates file `stage-b-posthoc/candidates.txt`, output `ab-posthoc/`, queued right after this study. Rule, written before any stage B run: recommend `-Xms256m` as the native default when, on the large workload, both docs and graph times have B/A 95% CI upper bound < 1.0, and no small workload (cold, oltp, sql, graph) has a B/A CI lower bound > 1.05; otherwise keep the GraalVM default. Label every number from it "post-hoc arm choice".

## Post-hoc stage B result (2026-10-24 22:25 KST, post-hoc arm choice)

Scored by `night_score.sh native-xms-ab-laptop-20261023@ab-posthoc` (laptop, ab.py --noise, cores 6,7 under the timed lock):

```
== native-xms-ab-laptop-20261023@ab-posthoc: DONE: rc=0 2026-10-24 21:49:35 ALLDONE; 0 round(s) on disk; fewest clean pairs over the figures: 10
fig-BvA-cold_create_ms: median ratio B vs A 0.995  95% CI [0.979, 1.035]
fig-BvA-cold_first_query_ms: median ratio B vs A 1.042  95% CI [0.989, 1.108]
fig-BvA-cold_import_ms: median ratio B vs A 1.005  95% CI [0.983, 1.195]
fig-BvA-cold_query_ms: median ratio B vs A 1.034  95% CI [0.984, 1.058]
fig-BvA-cold_rss_mib: median ratio B vs A 1.001  95% CI [1.000, 1.001]
fig-BvA-edges_500k_ms: median ratio B vs A 0.878  95% CI [0.861, 0.899]
fig-BvA-insert_100k_ms: median ratio B vs A 1.002  95% CI [0.997, 1.006]
fig-BvA-large_docs_ms: median ratio B vs A 0.906  95% CI [0.902, 0.914]
fig-BvA-large_graph_ms: median ratio B vs A 0.987  95% CI [0.976, 1.005]
fig-BvA-large_total_ms: median ratio B vs A 0.949  95% CI [0.941, 0.953]
fig-BvA-load_1M_ms: median ratio B vs A 0.969  95% CI [0.967, 0.975]
fig-BvA-lookup_10k_1st_ms: median ratio B vs A 1.013  95% CI [0.988, 1.022]
fig-BvA-lookup_10k_warm_ms: median ratio B vs A 0.985  95% CI [0.964, 1.015]
fig-BvA-peak_rss_cold_mib: median ratio B vs A 1.001  95% CI [1.000, 1.001]
fig-BvA-peak_rss_graph_mib: median ratio B vs A 1.181  95% CI [1.144, 1.195]
fig-BvA-peak_rss_large_mib: median ratio B vs A 0.989  95% CI [0.977, 1.105]
fig-BvA-peak_rss_oltp_mib: median ratio B vs A 1.244  95% CI [1.241, 1.249]
fig-BvA-peak_rss_sql_mib: median ratio B vs A 1.051  95% CI [1.048, 1.055]
```

Verdict by the rule written before the run: **keep the GraalVM default** (no `-Xms` in the native wheel). The rule needed both large-workload times with B/A CI upper bound < 1.0: large_docs passes, large_graph does not (its CI reaches above 1.0). -Xms256m also raises peak RSS on oltp, graph and sql (see above), which costs the native wheel its footprint advantage. Arm C (-Xms512m) is reported for the curve only, as planned.

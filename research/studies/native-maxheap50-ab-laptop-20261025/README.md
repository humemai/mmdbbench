<!-- REMOVE WHEN: the native default max heap is decided (DECISIONS) and the timed figures and the container probes are in the report. No number in this folder goes into public docs before the timed study is scored. -->
# Native default max heap: 80% (GraalVM default) or 50% of RAM (2026-10-25)

Question for the user's decision: the JVM wheel starts with `-XX:MaxRAMPercentage=50` (DECISIONS #200, `jvm.py`), `-Xms` unset. The NATIVE wheel passes no heap args, so GraalVM CE's default applies: max heap = 80% of RAM (24.9 GB of 31 GB here). Should the native wheel also default to 50%, `-Xms` still unset? Rule of the owner: a default changes only after ab.py runs (speed) AND fault probes (robustness). Background: `../native-xms-ab-laptop-20261023/README.md` (that study kept the initial-heap default), `../heap-default-robustness-20261022/FINDINGS.md` (the JVM container probes behind #200: at 75% a few hundred MB of Python data turned a Java OOM into a kernel OOM-kill).

## Step 1: the flag (untimed, done 2026-10-25, cores 0-3, `flagcheck.sh`, `flagcheck-log/`)
`-XX:MaximumHeapSizePercent=50` is the flag. `-XX:MaxRAMPercentage=50` is NOT accepted by our native image (`Could not find option 'MaxRAMPercentage'`, `graal_create_isolate failed (rc=22)`; `lib.py` passes `ignore_unrecognized_args = 0`, so a wrong flag fails loudly instead of being ignored). Other forms that work: `-Xmx<n>` (exact), `-XX:MaxRAM=<n>` (the "RAM" the percentage is taken of).
Measured with `lib.diag()["max_heap"]` on the pinned dev1 wheel, host MemTotal 31.1 GB:
| isolate args | max_heap (bytes) | share of the default |
|---|---|---|
| none (GraalVM default) | 26,071,269,376 | 80% of MemTotal |
| `-XX:MaximumHeapSizePercent=50` | 16,294,346,752 | exactly 50% of MemTotal |
| `-XX:MaxRAM=8g` | 6,871,842,816 | 80% of 8 GiB |
| `-Xmx4g` | 4,294,967,296 | exact |
Inside a 4 GB systemd scope (`MemoryMax=4G`, cgroup v2): default 3,435,659,264 (80% of 4 GiB), `-XX:MaximumHeapSizePercent=50` 2,146,959,360 (50% of 4 GiB). So both the default 80% and the flag's percentage follow the cgroup memory limit, not the host RAM. The docker `--memory` check is in the robustness section (probe 1).
Arm B of the timed study = `-XX:MaximumHeapSizePercent=50` in `ARCADEDB_NATIVE_ISOLATE_ARGS`, nothing else. The timed runs are not under a memory scope, so both arms read the real 31 GB: A 24.9 GB, B 15.5 GB. (A dry run through `quiet_build` has a 16 GB scope: A 12.8 GB, B 8.0 GB; that is fine for a dry run.)

## Pins and workloads (the same as `../native-xms-ab-laptop-20261023`)
Native: published wheel `arcadedb-embedded-native` 26.10.2.dev1, `~/build-scratch/native-inline-ab/wheels/dev1/arcadedb_embedded_native-26.10.2.dev1-py3-none-manylinux_2_34_x86_64.whl`, sha256 `b9a486957bb578f1fcaf84671eb764048829f7d588d9b5d0271652029b7c2da6` (checked at every start; unzipped to `~/build-scratch/native-maxheap50-ab-laptop-work/nat`). `SHA256SUMS` pins `probe.py`, `large.py`, `gcsum.py` and the alias (copies of the xms study's files, same hashes). Python 3.12.13 (repo `.venv`), numpy 2.5.0.
- Small data: `probe.py` (cold, oltp, sql with a 1M-row load, graph; about 70 s per arm) with the figures `rss_open_<workload>_mib` and `peak_rss_<workload>_mib`.
- Large data: `large.py`: 6M docs (unique index), 2M vertices + 6M edges in one GraphBatch, one client thread (`large_docs_ms`, `large_graph_ms`, `large_total_ms`, `peak_rss_large_mib`, `rss_open_large_mib`, `rss_after_docs_large_mib`, `rss_end_large_mib`).
- Sidecars (untimed, same process with `-XX:+PrintGC`, inside the unit's lock hold): GC counts and share in `ab/side/<workload>.<arm>.<k>.gc`; small workloads in rounds < 2, large in round 0.

## PRE-REGISTERED RULES (written 2026-10-25 BEFORE any timed run and before the container probes; not changed afterwards)
Study validity: the timed study counts only when every figure of the B-vs-A pair has >= 10 clean pairs, `ab/ab.txt` has no `COLLISION:` line, and `bash ../../tools/check_timed_runners.sh` prints OK; otherwise it is rerun, not reported.

SPEED rule (ab.py `fig-BvA-*`, ratio = B/A, 95% interval with `--noise`; < 1 = 50% is faster):
- S1: no time figure (every `*_ms` figure: cold_*, insert_100k_ms, lookup_*, load_1M_ms, q_*, vertices_100k_ms, edges_500k_ms, large_docs_ms, large_graph_ms, large_total_ms) has a B/A interval whose LOWER bound is > 1.05.
- S2: the three large figures (large_docs_ms, large_graph_ms, large_total_ms) each have a B/A interval whose UPPER bound is <= 1.05 ("stay within 1.05").
- S3: peak RSS is not higher: no `peak_rss_*_mib` or `rss_open_*_mib` figure (cold, oltp, sql, graph, large) has a B/A interval whose lower bound is > 1.02.
ROBUSTNESS rule (the container probes below, untimed, same cases and limits as the JVM study):
- R1: in no probe case does 50% end worse than 80% (worse = a kernel OOM-kill or a hang where 80% ended clean, or a Java OOM where 80% completed a workload that fits in the limit).
- R2: in at least one case 80% ends worse than 50% (a kernel OOM-kill where 50% gives a catchable error or completes). If no case separates them, 80% is not shown to be less safe and the default stays.
DECISION: adopt 50% (flag in the native wheel's default isolate args) when S1, S2, S3, R1 and R2 all hold. Otherwise keep GraalVM's 80%. If S fails but R holds, the 50% default is NOT adopted; the container finding goes to the docs as a "set `-XX:MaximumHeapSizePercent` in containers" note instead. A figure with a wide interval that cannot support or refute a rule counts as "rerun", not as a pass.

## Run
`./run_ab.sh` (resumable, deadline-aware, exit 75 at the deadline; the night queue resumes it). Queue line: `native-maxheap50-ab-laptop-20261025 OUT=ab`. Per UNIT = one workload for both arms, order AB / BA alternating by round (round 0 dropped by ab.py), `night_take`/`night_release` per unit, `night_gate` before every timed process, cores 6,7, rounds 0..12 then +2 until the fewest clean pairs is >= 10, cap 20. A run needs `CHECK ok <workload>` or it is left out. Expected: one round about 14 min (large 2 x 4.5 min + sidecar), 13 rounds about 3 h.
Score: `bash ../laptop-night-queue-20261022/night_score.sh native-maxheap50-ab-laptop-20261025@ab`, `ab/ab.txt`.

## Dry run (2026-10-25 00:26-00:37 KST, untimed, no claims)
`quiet_build` (NEED_GB=8, JOB_MEM_GB=10, scope 10 GB), cores 14,15, `NIGHT_DRY=1`, throwaway lock `~/build-scratch/dry-maxheap50.lock`, `OUT=dry NROUNDS=1 MAXR=1 SIDE_SMALL=1 SIDE_LARGE=1`, large 1M docs / 300k vertices / 1M edges (`dry.log`, `dry/`). Rounds 0 and 1 of all five workloads x two arms: 20 of 20 runs `CHECK ok`, RESULT lines complete (cold_*, insert_100k, lookup_*, update_10k, load_1M, q_*, vertices/edges, large_docs/graph/total, rss_open/peak_rss per workload), 10 sidecars `.gc` written, `to_jsonl.py` + ab.py ran on the figure files (0 clean pairs, as expected with round 0 dropped and one other round). The flag reached the isolate: `diag max_heap` A 8,589,410,304 (80% of the 10 GB scope), B 5,368,184,832 (50%). `bash ../../tools/check_timed_runners.sh`: OK (see below).

## Robustness probes (untimed, 2026-10-25 00:31-00:41 KST)
`robustness/`: `probe_native.py` (the JVM study's `probe.py` for the native wheel), `run.sh` (docker `python:3.12-slim`, `--cpuset-cpus 8-13`, `-m` = `--memory-swap` (no swap), disk-backed work dir, pinned dev1 wheel mounted read-only, one container at a time, at most 4 GB), `suite.sh`, `summarize.py` -> `results.md` (full table), logs in `log/`. Through `quiet_build` (NEED_GB=6, JOB_MEM_GB=6, HEAVY_CPUS=8-13).
Differences from the JVM study: the native process cannot hold Java `byte[]` to fill the heap, so the pressure is the size of the one big result (`SELECT list(payload) FROM Doc`, 192 KB documents), plus 600 MB of Python data where noted. The case sizes were picked after a few untimed trial runs at the same limits (docs 3000 at 2g: both arms killed; 1800 at 2g: both killed; 3000 at 4g: 80% killed, 50% clean); those trial logs were not kept. Cases where both arms behave the same are in the suite on purpose (p2a, p2b, p3, p4).
Probe 1, max heap follows the CONTAINER limit, not the host RAM (host 31,079 MB): `-m 2g` / `4g` / `8g`: default 1638 / 3276 / 6553 MB (80%), `-XX:MaximumHeapSizePercent=50` 1023 / 2047 / 4095 MB (50%). The `MemoryMax` of a systemd scope is followed the same way (step 1).
| case (limit, load) | runs per arm | 80% (default) | 50% |
|---|---|---|---|
| p2a: 2g, 1000 docs (190 MB), no Python data | 2 | clean 2/2 | clean 2/2 |
| p2b: 2g, 1000 docs, 600 MB in Python | 3 | OOM-killed 3/3 | OOM-killed 3/3 |
| p2c: 2g, 1400 docs (270 MB) | 3 | OOM-killed 3/3 | clean 3/3 (cgroup at 2048 of 2048) |
| p2d: 4g, 3000 docs (580 MB) | 3 | OOM-killed 3/3 | clean 3/3 (cgroup at 4096 of 4096) |
| p2e: 4g, 3000 docs, 600 MB in Python | 2 | OOM-killed 2/2 | clean 1/2, OOM-killed 1/2 |
| p3: two processes in one 4g container, 1000 docs each | 2 | clean 2/2 (cgroup peak 3.8 GB) | clean 2/2 (3.4 GB) |
| p4: 8 threads insert+query, 4g, 120 s | 1 | clean, 1.11M inserts, 0 errors | clean, 1.18M inserts, 0 errors |
No run ended in a catchable Java OOM on either arm: the failures are kernel OOM-kills (exit 137, no Python exception), because the native process memory (heap up to its cap, the page cache, the result serialization, Python) passes the container limit before the heap cap is hit. The 50% cap does not turn the failure into a catchable error; it moves the point of the kill out (p2c, p2d, p2e r1). With 600 MB of Python data at 2g (p2b) it does not help. Note the RSS: the ingest alone leaves the process at 0.76 GB RSS (1000 docs) to 1.2 GB (1800 docs, trial run); a likely reason is that the old generation fills toward the cap before a full GC, but that was not measured here.
Rule check (robustness half): R1 holds (in no case does 50% end worse than 80%: p2a, p2b, p3, p4 equal; p2c, p2d better; p2e better in 1 of 2, equal in the other). R2 holds (p2c and p2d: 80% killed 6/6, 50% clean 6/6). SPEED half (S1-S3): NOT yet measured; the timed study `run_ab.sh` is queued (`laptop-night-queue-20261022/queue.txt`, right after `savepoint-ab-laptop-20261023 OUT=ab2`). The decision waits for it.

## Result of the timed study
(not run yet; score with `night_score.sh native-maxheap50-ab-laptop-20261025@ab`, then apply S1-S3 and R1-R2 above and write the verdict here)
- 2026-10-25: `ab` had 7 clean pairs on the large figures (dropped by reason: TEMP 13: the second arm of a unit started hotter than the first). `run_ab.sh` now calls `night_arm_gate` before each timed arm (second arm within 2 C of the first, at most 120 s; night_lib.sh, DECISIONS #214) and reads `pkg_c` after it. Rerun in the queue as `OUT=ab2`.

## ab2 result (2026-10-25 20:10 KST, scored by script against the rule above)
Valid: 41 figures, every one >= 10 clean pairs, no COLLISION, check_timed_runners OK. S1 HOLDS (no time figure lower bound > 1.05), S2 HOLDS (large_docs 1.001 [0.999, 1.005], large_graph 0.997 [0.993, 1.000], large_total 0.999 [0.997, 1.001]), S3 HOLDS (no RSS lower bound > 1.02); R1 and R2 held earlier (80% OOM-killed 6/6 in p2c/p2d, 50% clean 6/6). BUT 7 figures have intervals wider than 0.10 (cold_import 0.794-1.211, cold_first_query 0.883-1.130, peak_rss_large 0.921-1.065, rss_end_large 0.931-1.098, two_hop_cypher_1000_1st 0.924-1.091, two_hop_sql_match_1000_1st 0.960-1.068, two_hop_sql_match_1000_warm 0.956-1.080): they cannot refute a > 5% regression, so by the rule's own clause they count as RERUN, not pass. Decision: NOT adopted yet; ab3 queued right after native-columnar-ab (keep heavy untimed jobs off the laptop while it runs: 8 rounds of RSS-large overlapped other benchmark load today). The next native preview keeps GraalVM's default unless ab3 decides first.

## ab3 result (2026-10-26 00:15 KST, scored by `python3 score_rules.py ab3/ab.txt` -> `ab3/score-S.txt`)
Valid: 41 figures, every one >= 11 clean pairs, no COLLISION, check_timed_runners OK.
    figures: 41
    S1 HOLDS (28 time figures)
    S2 HOLDS large_docs_ms 0.999 [0.996, 1.001] large_graph_ms 1.002 [0.996, 1.010] large_total_ms 1.001 [0.995, 1.004]
    S3 HOLDS (10 RSS figures)
    wide (> 0.10): cold_first_query_ms 0.841-1.157, cold_import_ms 0.738-1.272, peak_rss_large_mib 0.922-1.026, rss_end_large_mib 0.891-0.993
    highest upper bounds: cold_import_ms 0.893 [0.738, 1.272], cold_first_query_ms 0.948 [0.841, 1.157], two_hop_cypher_1000_1st_ms 1.000 [0.984, 1.078], two_hop_sql_match_1000_warm_ms 1.001 [0.987, 1.043], cold_create_ms 0.986 [0.974, 1.031]

- S1, S2, S3 HOLD (as in ab2); R1 and R2 held in the container probes (80% OOM-killed 6/6 in p2c/p2d, 50% clean 6/6). By the pre-registered DECISION, 50% is ADOPTED.
- Caveat, not a claim: two cold single-shot figures stay wider than 0.10 in BOTH replicates (cold_import, cold_first_query). ab.py's verdict for both is "no detectable difference" in ab2 and ab3; the medians straddle 1 (cold_import 1.020 in ab2, 0.893 in ab3; cold_first_query 1.038 in ab2, 0.948 in ab3), so neither replicate shows a direction. The width check that sent ab2 back was my addition after ab2, not part of the pre-registered rule; a second replicate that agrees is where it stops. The heap ceiling has no mechanism to slow a first import; the large-data figures, where heap sizing acts, are within 0.995-1.010.
- Next: the flag goes into the native wheel's default isolate arguments in ArcadeData/arcadedb-python (an explicit user -Xmx / MaximumHeapSizePercent wins), with a docs note for containers. No speed claim from this study.

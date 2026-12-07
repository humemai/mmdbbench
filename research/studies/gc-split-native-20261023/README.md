<!-- REMOVE WHEN: phase 0 of ../parallel-gc-ce-20261023/README.md is answered there (young versus full share of the native Serial GC time) and the numbers are folded into it. No number in this folder goes into public docs. -->
# Native Serial GC: young versus full share on the large workload (2026-10-23)

Question (phase 0 of `../parallel-gc-ce-20261023/README.md`): of the 14-20% of large runs that the native library spends in Serial GC, how much is young (Incremental) collections and how much is Full collections? That decides which parallel GC could help: #5362 parallelises only the copying scan, and its full-GC part does not apply to the compacting old generation that is the default since GraalVM 25.1.

UNTIMED diagnostic: single runs, no ab.py. It reports shares, counts and pause maxima; it makes no speed claim. Do not compare these runs' wall times with the earlier probes: VerboseGC and PrintGCTimes print many lines per collection.

## What it runs
- Library: the published preview wheel `arcadedb-embedded-native` 26.10.2.dev1 (GraalVM CE 25.4.4.1.1, `-O2`, `-march=compatibility`, Serial GC, compacting old generation, policy `adaptive2`). File `~/build-scratch/native-inline-ab/wheels/dev1/arcadedb_embedded_native-26.10.2.dev1-py3-none-manylinux_2_34_x86_64.whl`, sha256 `b9a48695...c2da6` (the script refuses any other hash), unzipped to `~/build-scratch/gc-split/nat`.
- Workload: `scale_probe.py`, a copy of `../native-alloc-20261022/scale_probe_dg.py` without `SP_STOP`, so all six phases run: `docs` (3M dict rows by `insert_many`, unique index on id), `graph` (1M vertices + 3M edges, one `GraphBatch`, single client whatever T is), `reads` (400k point, one-hop and count queries), `vec_load` (1M x 128-d float32 rows), `vec_build` (one `CREATE INDEX ... LSM_VECTOR`), `vec_search` (10k `vectorNeighbors`). The same workload as `../native-scale-20261022/README.md`.
- Client threads T = 1, 4, 8 (one process each, fresh database, sequential). Heap `-Xmx8g`, no `-Xms`, no young-size flag.
- Isolate options come in through `ARCADEDB_NATIVE_ISOLATE_ARGS`: `-Xmx8g -XX:+PrintGC -XX:+VerboseGC -XX:+PrintGCTimes`.

## GC flags (verified 2026-10-23 on this wheel, 1 GB heap smoke run on cores 14,15)
Names read in oracle/graal master (`SubstrateGCOptions`, `SerialGCOptions`, `GCImpl.printGCBefore/After`) and confirmed in the output of the wheel:
- `-XX:+PrintGC`: one line per collection, `[t s] GC(n) Pause Incremental GC|Full GC (cause) usedBefore M->usedAfter M ms`. The kind is in the text: Incremental = young collection, Full = whole heap.
- `-XX:+VerboseGC`: adds, per collection, `Eden`, `Survivor`, `Old`, `Free` before->after, and for GC(0) the header (policy, maximum heap and young size, chunk sizes).
- `-XX:+PrintGCTimes` (works only with VerboseGC): a `[GC nanoseconds:` block per collection with the time of every step. Young: `rootScan` (`scanFromDirtyRoots`, `blackenDirtyCardRoots`, `scanGreyObjects` = the copying scan), `referenceObjects`, `releaseSpaces`. Full (compacting): `rootScan` (marking, `scanFromRoots`), `oldPlanning`, `oldFixup`, `oldCompaction`, `releaseSpaces`. This confirms the compacting old generation is active in the wheel.
- `-XX:+PrintGCSummary`: accepted, but it prints only after the application's main method returns; the driver ends with `os._exit`, so nothing is printed. Not used.
- All GC lines go to stdout, mixed with the Java loggers (which do not end their lines with a newline). The parser finds the lines by regex and counts the GCs whose phase block was cut by other output.

## Files
- `start_gc_split.sh`: starts the detached waiter. The waiter polls `/proc/*/cmdline` for the exact command line `bash chain4.sh` (the laptop timed A/B of `../traversal-bisect-20261023`; `pgrep -f` would match its own shell) and, when it is gone, runs `run_gc_split.sh` through `quiet_build.sh` with `NEED_GB=12 JOB_MEM_GB=13 HEAVY_CPUS=4,5,8-15` (never cores 6,7). NEED_GB 12 = 8 GB heap limit plus off-heap and the Python process; the earlier runs of this workload peaked at 3.3-3.7 GB RSS. Log of the waiter: `waiter.out`.
- `run_gc_split.sh`: the three runs, then the report. Env: `GS_THREADS` (default `1 4 8`), `GS_HEAP`, `GS_OUT`, `GS_WORK`, `SP_*` (workload size). Resumable: a run with an existing `out/native-tN.json` is skipped.
- `gc_split.py OUTDIR`: the parser, prints Markdown (also to `out/report.md`).
- `scale_probe.py`: the driver.
- `out/` (written by the job): `native-tN.log` (all stdout, includes the GC blocks), `native-tN.json` (phase wall and start/end seconds, counts, peak RSS), `native-tN.rc`, `arms.txt` (wheel, hash, flags, cpus, kernel), `report.md`, `report.err`, `gc-split.done` (marker, written last).

## How to read `out/report.md`
Per thread count:
1. The phase table: wall seconds of the phase; young and full collections each with count, total seconds, max pause and share of the phase wall; then the GC share of wall and the split of the GC time into young and full. The row `all phases` sums the phases (wall = sum of the phase walls, without the DDL and count queries between phases).
2. The heap table: used heap before and after each kind of collection (median and max) and the old generation after (max), per phase.
3. "Where the time goes inside" the young and the Full collections: the step times as a share of that kind's collection time. Read it like this:
   - the share of `scanGreyObjects` among young collections is the part a parallel copying scan (#5362, G1/Shenandoah-style workers) can spread over cores; `blackenDirtyCardRoots` is the remembered-set part;
   - for Full collections, `rootScan` is marking, and `oldPlanning`, `oldFixup`, `oldCompaction` are the single-threaded compacting phases that #5362 does not touch (its code is reachable only with `-H:-CompactingOldGen`).
4. The last table compares T = 1, 4, 8: wall, young seconds, full seconds, GC share of wall, young and full share of GC.

How the numbers are attributed: a pause belongs to the phase whose start second (driver clock, seconds since the process started) is the latest one not after the pause's timestamp (isolate uptime). The two clocks differ by the interpreter start up and imports, under a second; pauses between two phases go to the earlier phase. The `graph` phase has one client thread whatever T is. Single runs: shares vary by a few percent between neighbouring runs; read the direction, not the decimals.

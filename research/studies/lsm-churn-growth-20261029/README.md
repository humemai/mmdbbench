# LSM index file growth under a documents-only churn (2026-10-29)

JVM flags: no `-XX:+UseCompactObjectHeaders` and default object headers on purpose; the claim is on-disk file sizes (MEASURE 0, no heap or timing figure), which object headers do not change.

Purpose: ArcadeData/arcadedb#10746, "Observation 2" (the slowdown follows the LSM index files while live data stays flat). lvca fixed the GraphBatch edge-page part and wrote: "The LSM index growth you mentioned ("Observation 2") works differently and is not covered here. Please open a separate issue if you still see it." This is the Java reproducer against the engine API for that separate issue. Sizes are the claim (MEASURE 0); `ms_last` is information only.

## Workload (`LsmChurnGrowth.java`)

Embedded `DatabaseFactory` in `/tmp/db`, one `Doc` document type with `BUCKETS 1`, properties `id` LONG, `grp` INTEGER, `payload` STRING (96 random lowercase characters), a UNIQUE LSM index on `id` and a NOTUNIQUE LSM index on `grp`. Per round (single thread, `Random(7)`):

1. insert 200 documents in one transaction (`id` increasing, `grp = id % 50`);
2. 25 SQL updates, each in its own transaction: `UPDATE Doc SET payload = ?, grp = ? WHERE id = ?` on a random live id (new random payload and group);
3. once the window is full (round > 60): `DELETE FROM Doc WHERE id < ?` (its own transaction) that removes the oldest round.

Live data is flat at 60 x 200 = 12000 documents from round 60 on. Every `SAMPLE_EVERY` rounds it prints `SAMPLE round= live= db_bytes= files= ms_last=` followed by one `FILE name bytes` line per index file (extension contains `idx`) and per Doc bucket, plus `OTHER name bytes` lines for all other files (dictionary, schema, WAL). The final `RESULT` line has the first and last sample's total index bytes and largest index file, the live count, the Java version, and the engine version and commit. The database is closed at the end.

## Run

```
bash run.sh JARS_DIR JDK TAG [ROUNDS] [SAMPLE_EVERY]     # defaults 3000 and 100
```

Docker `eclipse-temurin:<JDK>-jdk`, `--cpuset-cpus 4,5`, `-m 2g`, `-Xmx1g`, `--add-modules jdk.incubator.vector`, jars mounted read-only. Output `out/TAG.log` (all) and `out/TAG.txt` (SAMPLE, FILE, OTHER, RESULT lines). Exit 1 when there is no RESULT line. Laptop smoke goes through the wrapper:

```
MEASURE=0 NEED_GB=2 JOB_MEM_GB=3 HEAVY_CPUS=4,5 bash tools/quiet_build.sh bash repros/lsm-churn-growth-20261029/run.sh JARS 25 smoke-jdk25 100 20
```

## Jars

`$BUILD_SCRATCH/jars-65b0ad7d33/arcadedb-lib`: ArcadeDB main at commit `65b0ad7d33679fc7148e7724d4dfc5aa7b8f1124` (2026-10-28, 26.11.1-SNAPSHOT, CI run 40773395731), which already contains the GraphBatch fix (#10836). Queue lines: `lsmchurn-65b0ad7d33-jdk21` and `lsmchurn-65b0ad7d33-jdk25`, 3000 rounds, sample every 100.

## Smoke (JDK 25.0.4, 100 rounds, sample every 20, 2026-10-29)

```
SAMPLE round=20 live=4000 db_bytes=4994042 files=9 ms_last=669
SAMPLE round=40 live=8000 db_bytes=12754740 files=9 ms_last=233
SAMPLE round=60 live=12000 db_bytes=24571299 files=9 ms_last=210
SAMPLE round=80 live=12000 db_bytes=47114969 files=9 ms_last=404
SAMPLE round=100 live=12000 db_bytes=81864961 files=9 ms_last=398
RESULT rounds=100 index_bytes_first=524288 index_bytes_last=786432 largest_index_first=262144 largest_index_last=524288 live=12000 java=25.0.4 engine=26.11.1-SNAPSHOT 65b0ad7d33679fc7148e7724d4dfc5aa7b8f1124
```

Smoke notes: live reaches 12000 at round 60 and stays. The unique index file went 262144 to 524288 bytes within 100 rounds, the non-unique stayed at 262144. `db_bytes` is dominated by `txlog_0.wal` (3.8 MB at round 20, 79 MB at round 100, not index data), so read index growth from the FILE lines and the RESULT index bytes, not from `db_bytes`. Doc bucket 589824 to 1769472 bytes while filling and flat-ish after round 60 (1638400 to 1769472). The smoke is too short to say anything about the 3000-round question.

Filed 2026-10-29 11:35 KST as ArcadeData/arcadedb#10919. Runs: main-65b0ad7d33-jdk21/25 (3000 rounds, plain, byte-identical index files), series6000-65b0ad7d33-jdk25 (LsmChurnSeries, default threshold 10: full compaction between rounds 5000 and 5250), fs3-65b0ad7d33-jdk25 (threshold 3: full compaction near round 1900, lower peak). `CLS=` and `JOPTS=` select the class and JVM options in run.sh.

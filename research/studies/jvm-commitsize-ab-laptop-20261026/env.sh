# sourced by run_ab.sh / run_one.sh / prep.sh. REMOVE WHEN: the jvm-commitsize-ab-laptop study (README in this folder) is finished and its verdict is folded into DECISIONS (bulk-insert commit-size defaults, backlog J-06).
# RE-PINNED 2026-11-03 (README amendment, backlog TA-8): ONE CI wheel, all arms on it: arcadedb-jvm 26.11.1.dev0 (py3-none-manylinux_2_28, import arcadedb) of ArcadeData/arcadedb-python main 413f54ffe1, run 41646452646 (Test JVM (arcadedb-jvm), artifact wheel-linux-amd64), engine jars 26.11.1-SNAPSHOT build b34a11bc75 inside it. New BASE (the wheel copy, tree and work dirs of the retired pin stay untouched). Older comments below are history.
# RE-PINNED 2026-10-29 (OPEN-ITEMS #90): ONE wheel, all arms on it: the JVM build of ArcadeData/arcadedb-python main 4d012f3114 (dist arcadedb-jvm, import arcadedb, py3-none-manylinux_2_28) built locally with the engine jars of ArcadeData/arcadedb main e353330c5c
# (has #10821, #10852, #10836, #10904, #10920; arcadedb-python #82 insert_many, #94 JVM flags): ~/build-scratch/merged-wheels-4d012f3114/jvm-e353330c5c (SOURCE.txt there). Was: the CI wheel of run 40232036778 (head 5df565c378, 2026-10-25), sha 2ae8560e. prep.sh keeps a copy in $BASE/wheels.
# The arms differ only in the commit size the workload passes (commit_ab.py).
BASE=$HOME/build-scratch/jvm-commitsize-ab-413f54ffe1
WHEEL=jvm
WHEEL_SRC=$BUILD_SCRATCH/jvm-glue-repin-413f54ffe1/dl/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
WHEEL_NAME=$(basename "$WHEEL_SRC")
WHEEL_FILE=$BASE/wheels/jvm-413f54ffe1/$WHEEL_NAME
WANT_SHA=1df4d16f396f42edb87bc38349ccd0758e4e5f57e22bef51cfecd2f5b910b255
WANT_TREE=134a9fb1a3cec1ce4014d74c17d2fa9bccb7f8d421b359391c574a7b9b38b257                                         # find . -type f (no .pyc) | sort | sha256sum | sha256sum
TREE=$BASE/x/jvm-413f54ffe1                                          # the unzipped wheel; PYTHONPATH of every run (the package imports as `arcadedb`; JPype1 comes from the uv cache)
PYV=3.12
NP=2.5.4                                                  # numpy and JPype are in the uv cache (every study of this laptop runs uv --offline)
JP=1.7.1
# JVM heap = the BINDINGS' DEFAULT, no heap flag is passed: arcadedb/jvm.py adds -XX:MaxRAMPercentage=50 (_DEFAULT_MAX_RAM_PERCENTAGE) when no -Xmx/-XX:MaxRAMPercentage/-XX:MaxRAM is given, i.e. a max heap of 50% of the RAM the JVM sees
# (about 15.2 GiB of this laptop's 30.4 GiB), and no -Xms (initial heap 1/64 of RAM). The GC is the JVM's own default (G1 on 2 cores and >= 2 GB; commit_ab.py fails the run if it is not G1). Each run prints the heap it got
# (RESULT jvm_heap_max_mib) and score.py refuses to score runs that disagree.
JVM_HEAP_NOTE="bindings default: -XX:MaxRAMPercentage=50 of the RAM the JVM sees, no -Xms (no heap flag passed)"
# Sidecar runs only (untimed): the JVM's own unified GC log into a file (-Xlog:<selectors>:file=<path>, default decorators uptime,level,tags), written by the JVM itself, not through stdout.
GCLOG_SEL=${GCLOG_SEL:-gc=info,gc+plab=debug}
SIDE_FLAGS="-Xlog:$GCLOG_SEL:file=<side-log>"
PROG=$H/commit_ab.py
WORK=${WORK:-$BASE/work}

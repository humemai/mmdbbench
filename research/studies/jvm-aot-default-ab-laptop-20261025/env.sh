# sourced by run_ab.sh / run_one.sh / prep.sh. REMOVE WHEN: the jvm-aot-default-ab-laptop study (README.md in this folder) is finished and its verdict is folded into DECISIONS (JVM wheel AOT default).
# RE-PINNED 2026-11-03 (README amendment, backlog TA-7): ONE CI wheel for all arms: arcadedb-jvm 26.11.1.dev0 (py3-none-manylinux_2_28) of ArcadeData/arcadedb-python main 413f54ffe1, run 41646452646 (Test JVM (arcadedb-jvm), artifact wheel-linux-amd64), engine jars 26.11.1-SNAPSHOT build b34a11bc75 inside it; src/arcadedb/aot.py on main is still opt-in (off by default), which is what A measures. New BASE (cache, tree, cold DB of the retired pin stay untouched). Older comments below are history.
# RE-PINNED 2026-10-29 (OPEN-ITEMS #90): ONE wheel for all arms: the JVM wheel `arcadedb-jvm` (import `arcadedb`, py3-none-manylinux_2_28) of ArcadeData/arcadedb-python main 4d012f3114 with the engine jars of ArcadeData/arcadedb main e353330c5c (src/arcadedb/aot.py still opt-in, #94 changed the JVM start flags). Was: the retired humemai main CI wheel 78e97b1cff (arcadedb_embedded, cp312). prep.sh copies it once to $BASE/wheels/main/ (a rebuild of ~/build-scratch/merged-wheels-4d012f3114
# cannot change the arm), unzips it once to $TREE (tree hash pinned); every run puts $TREE on PYTHONPATH, JPype1 comes from the uv cache (uv run --offline --with). The arms differ ONLY in ARCADEDB_AOT (run_one.sh).
BASE=${JAD_BASE:-$HOME/build-scratch/jvm-aot-default-ab-413f54ffe1}
WHEEL_SRC=$BUILD_SCRATCH/jvm-glue-repin-413f54ffe1/dl/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
WHEEL_FILE=$BASE/wheels/main/$(basename "$WHEEL_SRC")
WANT_SHA=1df4d16f396f42edb87bc38349ccd0758e4e5f57e22bef51cfecd2f5b910b255
WANT_TREE=134a9fb1a3cec1ce4014d74c17d2fa9bccb7f8d421b359391c574a7b9b38b257                                   # find . -type f (no .pyc) | sort | xargs sha256sum | sha256sum | cut -d' ' -f1, of $TREE after unzip
TREE=$BASE/x/main
PYV=3.12; NP=2.5.4; JP=1.7.1                              # all three in the uv cache (offline)
HEAP_ARGS="-Xmx4g"                                        # the same explicit heap for every arm (as bindings-profile-20261025): a run under quiet_build's cgroup and a queue run are then the same
ONAME=$(basename "${OUT:-ab}")
CACHE_DIR=$BASE/cache-$ONAME                              # the trained cache lives here, ONE per OUT directory, created before round 0 (prep.sh); a rerun with another OUT trains its own
CACHE=$CACHE_DIR/study.aot                                 # ARCADEDB_AOT_CACHE of arm B (the bindings' own flow decides everything else: lock, training tmp file, promotion, validation, AOTMode=auto)
COLDDB=$BASE/colddb                                        # the small graph DB every cold run opens (a fresh copy per process)
WORK=$BASE/work
PROG=$H/aot_ab.py
COLD_N=${COLD_N:-5}                                        # cold processes per arm per round: the round's cold figure is their median
STEADY_N=${STEADY_N:-1}                                    # steady processes per arm per round

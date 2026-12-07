# sourced by run_ab.sh / run_one.sh / prep.sh / build_template.sh. REMOVE WHEN: the jvm-gc-ab-laptop study is finished and its verdict is folded into DECISIONS (JVM garbage collector default / documented options of arcadedb-jvm).
# RE-PINNED 2026-10-29 (OPEN-ITEMS #90): ONE wheel, all arms on it: the JVM wheel `arcadedb-jvm` (import `arcadedb`, py3-none-manylinux_2_28) of ArcadeData/arcadedb-python main 4d012f3114 with the engine jars of ArcadeData/arcadedb main e353330c5c
# (~/build-scratch/merged-wheels-4d012f3114/jvm-e353330c5c, SOURCE.txt there; allocation per row dropped since the old pin). Was: the CI wheel of run 40232036778 (head 5df565c378, 2026-10-25), sha 2ae8560e, shared with jvm-commitsize-ab-laptop-20261026;
# the commitsize study is re-pinned to the SAME new wheel, so the A arm stays comparable with its G1 figures. The read-phase template is rebuilt on the new wheel (TPL below, template.sha).
BASE=$HOME/build-scratch/jvm-gc-ab-e353330c5c
WHEEL=jvm
WHEEL_SRC=$BUILD_SCRATCH/merged-wheels-4d012f3114/jvm-e353330c5c/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
WHEEL_NAME=$(basename "$WHEEL_SRC")
WHEEL_FILE=$BASE/wheels/jvm-e353330c5c/$WHEEL_NAME
WANT_SHA=a829d465dacd387ef78def80fb96311be8e5277047f367f6a9ef9fbb623943d1
WANT_TREE=c763f5ab659672cff7b5f14bf20ca30b48aebf82f574e81060d176ce5fe30a09                                         # find . -type f (no .pyc) | sort | sha256sum | sha256sum
TREE=$BASE/x/jvm-e353330c5c                                          # the unzipped wheel; PYTHONPATH of every run (the package imports as `arcadedb`; JPype1 comes from the uv cache)
PYV=3.12
NP=2.5.4                                                  # numpy and JPype are in the uv cache (every study of this laptop runs uv --offline)
JP=1.7.1
# READ-PHASE TEMPLATE: one database (D 1M mixed documents + UNIQUE id, P 100k x 128-d vectors + LSM_VECTOR, V/E 200k/500k graph) built ONCE, untimed, by build_template.sh on the same wheel with the default G1;
# every read run copies it to $WORK/read.<arm>/db and opens the copy, so all arms read byte-identical data. WANT_DB = find|sha256sum|sha256sum of the template dir (set `WANT_DB=` empty for dry runs with a throwaway template).
TPL=${TPL:-$BASE/template}
if [ -z "${WANT_DB+x}" ]; then if [ -s "$H/template.sha" ]; then WANT_DB=$(cat "$H/template.sha"); else WANT_DB=MISSING-template.sha; fi; fi   # template.sha is written after the one build and pinned in SHA256SUMS; a dry run sets WANT_DB= (empty) itself
# JVM heap = the BINDINGS' DEFAULT for every arm (-XX:MaxRAMPercentage=50 added by arcadedb/jvm.py when no max-heap flag is given; no -Xms). Each run prints jvm_heap_max_mib (MaxHeapSize); score.py refuses runs that differ by more than 1%.
JVM_HEAP_NOTE="bindings default: -XX:MaxRAMPercentage=50 of the RAM the JVM sees, no -Xms (no heap flag passed)"
# arm -> the collector flags (the ONLY difference). A and Z: none (the JVM default, G1 on >= 2 CPUs and >= 2 GB). Shenandoah generational is a product flag on this JRE (no -XX:+UnlockExperimentalVMOptions needed); ZGC on JDK 25 is generational-only
# (-XX:+ZGenerational is "Ignoring option ZGenerational; support was removed in 24.0", so it is NOT passed).
arm_flags() { case $1 in A|Z) echo "";; B) echo "-XX:+UseParallelGC";; C) echo "-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational";; D) echo "-XX:+UseZGC";; *) return 1;; esac; }
ARMS_NOTE="A default (G1, no flag); B -XX:+UseParallelGC; C -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational; D -XX:+UseZGC (generational, the only mode); Z = A again (A/A control)"
# Sidecar runs only (untimed): the JVM's own unified log into a file. safepoint=info gives every pause of every collector the same way (G1, Parallel, Shenandoah, ZGC), gc=info the collections and their causes (System.gc()).
GCLOG_SEL=${GCLOG_SEL:-gc=info,safepoint=info}
SIDE_FLAGS="-Xlog:$GCLOG_SEL:file=<side-log>"
PROG=$H/gc_ab.py
WORK=${WORK:-$BASE/work}

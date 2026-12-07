# sourced by run_ab.sh / run_one.sh / prep.sh / tpl.sh. REMOVE WHEN: the reopen-first-query-ab-laptop study (README in this folder) is finished and its verdicts are folded into the `which-package` docs page and the agent-memory docs ("opening an existing database" rows) and backlog row M-01.
# RE-PINNED 2026-11-06 (README amendment, tools/repin_pair.sh): pair merged-wheels-pair-release-26.11.1 (bindings 2f28a328be, engine a3a5d12457), native sha256 3baccb356e5b48425c7d1c7d6f916b3a646a8429cf82ae595bcecdb9e30c8c54, jvm sha256 fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934; SRC = $BUILD_SCRATCH/merged-wheels-pair-release-26.11.1. Older comment lines describe the earlier pins (history).
# RE-PINNED 2026-10-30 (README amendment): matched dev pair, native = arcadedb 26.11.1.dev0 (bindings 4d012f3114, engine e353330c5c, $BUILD_SCRATCH/native-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl), jvm = arcadedb-jvm (bindings 4d012f3114, engine jars e353330c5c); SRC = $BUILD_SCRATCH/merged-wheels-pair-4d012f3114-e353330c5c. The comments below describe the earlier pin (history).
# TWO wheels, one per backend, both built from ArcadeData/arcadedb-python main head e60a748617 (2026-10-25 22:00 UTC; CI runs JVM 40238118924, native 40238118922, both success; version 26.11.1.dev0), the same pair as ../which-package-ab-laptop-20261026:
#   native = dist `arcadedb` (GraalVM native-image library over ctypes, no JVM; links engine 26.10.2), JVM = dist `arcadedb-jvm` (JPype on the bundled JDK 25; ships engine 26.11.1-SNAPSHOT jars). Both import as `arcadedb`, so a run puts ONE tree on PYTHONPATH.
# Arms: A = native (the reference), B = JVM, Z = native again (the A/A control). Ratios are reported native/JVM (score.py inverts ab.py's B/A).
BASE=$HOME/build-scratch/reopen-first-query-ab-pair-release-26.11.1
SRC_MERGED=$HOME/build-scratch/merged-wheels-pair-release-26.11.1            # where the two CI wheels were downloaded and hashed; prep.sh copies them into $BASE/wheels once
JVM_WHEEL_NAME=arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl
NAT_WHEEL_NAME=arcadedb-26.11.1-py3-none-manylinux_2_28_x86_64.whl
JVM_WHEEL=$BASE/wheels/jvm/$JVM_WHEEL_NAME;  JVM_SHA=fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934
NAT_WHEEL=$BASE/wheels/native/$NAT_WHEEL_NAME; NAT_SHA=3baccb356e5b48425c7d1c7d6f916b3a646a8429cf82ae595bcecdb9e30c8c54
JVM_TREE_SHA=1f633fd7914aa46dd4f3c4922bb88c30bd804563c873fc60b0b5040554f6db74      # find . -type f (no .pyc, no __pycache__) | sort | xargs sha256sum | sha256sum (same wheels, same trees as the which-package study)
NAT_TREE_SHA=501b5235b5f8d5e26a0715ba3cc54fda1fee7748fe2870b784329e02fba74be9
TREE_JVM=$BASE/x/jvm; TREE_NAT=$BASE/x/native                      # the unzipped wheels; PYTHONPATH of every run
WHEEL_ID="jvm $JVM_SHA native $NAT_SHA"
PYV=3.12
NP=2.5.4                                                           # numpy (template build only: the vectors) and JPype come from the uv cache: every study of this laptop runs uv --offline
JP=1.7.1                                                           # JPype1 for the JVM arm only
# HEAP. JVM arm: the bindings' default, no flag (arcadedb/jvm.py adds -XX:MaxRAMPercentage=50, G1, no -Xms). Native arms (A, Z): the wheel default is -XX:MaximumHeapSizePercent=50 (Serial GC, no -Xms) of the memory the isolate sees; the equal EXPLICIT -Xmx
# (50% of MemTotal, in MiB) is passed so that queue runs and quiet_build dry runs (a memory scope) agree. Every run prints the heap it got (INFO heap_max_mib=) and score.py marks the study WEAK if the kept runs of one backend disagree.
NATIVE_XMX="-Xmx$(awk '/MemTotal/{print int($2*0.5/1024)}' /proc/meminfo)m"
HEAP_NOTE="JVM: bindings default -XX:MaxRAMPercentage=50 (G1), no flag; native: explicit $NATIVE_XMX = the wheel default of 50% of RAM (Serial GC)"
SWEEP_HEAPS="512m 768m 1g 1536m 2g 3g"                             # untimed d4 sidecar sweep (explicit -Xmx on BOTH wheels), rounds < SIDE
SCALE=${SCALE:-1}; export SCALE                                    # dry runs only: divides every size (shapes.py); the templates record the scale they were built with
TPL=${TPL:-$BASE/tpl}                                              # template databases, built ONCE (tpl.sh), pinned by MANIFEST; every run copies one (copy not timed)
WORK=${WORK:-$BASE/work}
PROG=$H/reopen_ab.py
SHAPES="d1 d2 d3 d4"
UNITS_ALL="d1 d2 d3 d4 d4w"
th() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }

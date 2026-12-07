# sourced by run_ab.sh / run_one.sh / prep.sh / build_template.sh (H = this folder, set by the caller). REMOVE WHEN: the bulk-update-delete-ab-laptop study (README in this folder) is finished and its verdict is folded into the bindings docs (bulk updates and deletes) and BACKLOG row N-10.
# RE-PINNED 2026-11-06 (README amendment, tools/repin_pair.sh): pair merged-wheels-pair-release-26.11.1 (bindings 2f28a328be, engine a3a5d12457), native sha256 3baccb356e5b48425c7d1c7d6f916b3a646a8429cf82ae595bcecdb9e30c8c54, jvm sha256 fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934; SRC = $BUILD_SCRATCH/merged-wheels-pair-release-26.11.1. Older comment lines describe the earlier pins (history).
# RE-PINNED 2026-10-30 (README amendment): matched dev pair, native = arcadedb 26.11.1.dev0 (bindings 4d012f3114, engine e353330c5c, $BUILD_SCRATCH/native-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl), jvm = arcadedb-jvm (bindings 4d012f3114, engine jars e353330c5c); SRC = $BUILD_SCRATCH/merged-wheels-pair-4d012f3114-e353330c5c. The comments below describe the earlier pin (history).
# TWO wheels, both from ArcadeData/arcadedb-python: native wheel from main 322be0741e (test-native.yml run 40800353873, links engine 26.10.2), JVM wheel from main 4d012f3114 with engine jars of ArcadeData/arcadedb main e353330c5c (built locally, scripts/build.sh); re-pinned 2026-10-29 (README amendment), version 26.11.1.dev0, already downloaded and hashed in $SRC (SHA256SUMS there).
# The arms are WRITE PATTERNS inside one wheel; the two wheel families are scored separately and never compared to each other. prep.sh keeps a private copy of each wheel under $BASE/wheels and unzips each once into $BASE/x/<wheel>.
BASE=$HOME/build-scratch/bulk-update-delete-ab-pair-release-26.11.1
SRC=$HOME/build-scratch/merged-wheels-pair-release-26.11.1
JVM_NAME=arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl
NATIVE_NAME=arcadedb-26.11.1-py3-none-manylinux_2_28_x86_64.whl
JVM_FILE=$BASE/wheels/jvm/$JVM_NAME;       JVM_SRC=$SRC/jvm/$JVM_NAME
NATIVE_FILE=$BASE/wheels/native/$NATIVE_NAME; NATIVE_SRC=$SRC/native/$NATIVE_NAME
JVM_SHA=fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934
NATIVE_SHA=3baccb356e5b48425c7d1c7d6f916b3a646a8429cf82ae595bcecdb9e30c8c54
JVM_TREE_SHA=1f633fd7914aa46dd4f3c4922bb88c30bd804563c873fc60b0b5040554f6db74       # find . -type f (no .pyc) | sort | sha256sum | sha256sum (same wheels as ../ingest-index-matrix-ab-laptop-20261026)
NATIVE_TREE_SHA=501b5235b5f8d5e26a0715ba3cc54fda1fee7748fe2870b784329e02fba74be9
TREE_JVM=$BASE/x/jvm; TREE_NATIVE=$BASE/x/native            # unzipped wheels; PYTHONPATH of every run (both import as `arcadedb`)
PYV=3.12
NP=2.5.4                                                    # numpy and JPype are in the uv cache (every study of this laptop runs uv --offline); JPype only for the JVM wheel
JP=1.7.1
# Heap = the wheels' own defaults. JVM: arcadedb/jvm.py adds -XX:MaxRAMPercentage=50 when no maximum is given, no -Xms, G1 (no flag passed). Native: arcadedb/_native/lib.py adds -XX:MaximumHeapSizePercent=50 (HEAP_PERCENT) of the RAM
# the image sees; it depends on the RAM seen, so the equal explicit flag is written here (as ../ingest-index-matrix-ab-laptop-20261026/env.sh does) and a run under quiet_build's memory scope agrees with a queue run. No -Xms.
NATIVE_ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.5/1024)}' /proc/meminfo)m"
# TEMPLATE databases (one per wheel family, built once and untimed by that wheel: build_template.sh / prebuild.sh), hash-pinned in template-<wheel>.sha256 (checked by prep.sh), copied per run by run_one.sh (the copy is not timed).
TPL_ROOT=${TPL_ROOT:-$BASE/tpl}
TPL_N=${TPL_N:-1000000}
CHUNK=${CHUNK:-10000}          # transaction size of the loop arms B, C, D (E = one transaction)
LOOP_ROWS=${LOOP_ROWS:-0}      # 0 = every loop arm handles every touched row; N > 0 = cap the loop arms (B C D E) at the first N touched ids (the README says if it is used)
PROG=$H/bulk_ab.py
WORK=${WORK:-$BASE/work}

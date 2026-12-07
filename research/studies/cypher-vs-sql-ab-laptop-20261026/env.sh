# sourced by run_ab.sh / run_one.sh / prep.sh. REMOVE WHEN: the cypher-vs-sql-ab-laptop study (README in this folder) is finished and its per-shape language table is in the bindings docs.
# RE-PINNED 2026-11-06 (README amendment, tools/repin_pair.sh): pair merged-wheels-pair-release-26.11.1 (bindings 2f28a328be, engine a3a5d12457), native sha256 3baccb356e5b48425c7d1c7d6f916b3a646a8429cf82ae595bcecdb9e30c8c54, jvm sha256 fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934; SRC = $BUILD_SCRATCH/merged-wheels-pair-release-26.11.1. Older comment lines describe the earlier pins (history).
# RE-PINNED 2026-10-30 (README amendment): matched dev pair, native = arcadedb 26.11.1.dev0 (bindings 4d012f3114, engine e353330c5c, $BUILD_SCRATCH/native-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl), jvm = arcadedb-jvm (bindings 4d012f3114, engine jars e353330c5c); SRC = $BUILD_SCRATCH/merged-wheels-pair-4d012f3114-e353330c5c. The comments below describe the earlier pin (history).
# TWO wheels, both from ArcadeData/arcadedb-python: native wheel from main 322be0741e (test-native.yml run 40800353873, links engine 26.10.2), JVM wheel from main 4d012f3114 with engine jars of ArcadeData/arcadedb main e353330c5c (built locally, scripts/build.sh); re-pinned 2026-10-29 (README amendment), version 26.11.1.dev0. Both import as `arcadedb`, so a run puts ONE tree on PYTHONPATH.
# The arms are QUERY LANGUAGES inside one wheel (A = SQL, B = openCypher, Z = SQL again); the two wheels are scored separately (cvs_ab.py, README.md). Private copies live in $BASE/wheels (prep.sh), copied once from ~/build-scratch/merged-wheels-pair-4d012f3114-e353330c5c.
BASE=$HOME/build-scratch/cypher-vs-sql-ab-pair-release-26.11.1
SRC=$HOME/build-scratch/merged-wheels-pair-release-26.11.1
WHEEL_JVM=$BASE/wheels/jvm/arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl
WHEEL_NATIVE=$BASE/wheels/native/arcadedb-26.11.1-py3-none-manylinux_2_28_x86_64.whl
SHA_JVM=fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934
SHA_NATIVE=3baccb356e5b48425c7d1c7d6f916b3a646a8429cf82ae595bcecdb9e30c8c54
TREE_SHA_JVM=1f633fd7914aa46dd4f3c4922bb88c30bd804563c873fc60b0b5040554f6db74       # find . -type f (no .pyc) | sort | sha256sum | sha256sum
TREE_SHA_NATIVE=501b5235b5f8d5e26a0715ba3cc54fda1fee7748fe2870b784329e02fba74be9
TREE_JVM=$BASE/x/jvm; TREE_NATIVE=$BASE/x/native
PYV=3.12
NP=2.5.4                                                  # numpy and JPype are in the uv cache (every study of this laptop runs uv --offline)
JP=1.7.1
# JVM heap = the BINDINGS' DEFAULT, no heap flag is passed: arcadedb/jvm.py adds -XX:MaxRAMPercentage=50 (_DEFAULT_MAX_RAM_PERCENTAGE) when no max-heap flag is given (50% of the RAM the JVM sees, no -Xms), G1 on 2 cores and >= 2 GB.
# native heap = the wheel's default written as an explicit flag: arcadedb/_native/lib.py adds -XX:MaximumHeapSizePercent=50 (HEAP_PERCENT) when no -Xmx/-XX:MaximumHeapSizePercent/-XX:MaxRAM is given, i.e. 50% of the memory the isolate sees;
# the explicit -Xmx of 50% of MemTotal is the same number on the night queue, and a quiet_build scope (which would shrink the percentage) cannot change it. No -Xms (GraalVM Serial GC, initial heap 128 MB).
ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.5/1024)}' /proc/meminfo)m"
HEAP_NOTE="JVM: bindings default -XX:MaxRAMPercentage=50, no flag passed; native: $ISOLATE_ARGS (= the wheel's default 50% as an explicit flag), no -Xms"
PROG=$H/cvs_ab.py
WORK=${WORK:-$BASE/work}

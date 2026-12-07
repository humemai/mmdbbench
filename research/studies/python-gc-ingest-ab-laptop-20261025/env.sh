# sourced by run_ab.sh / run_one.sh / prep.sh. REMOVE WHEN: the python-gc-ingest-ab-laptop study (README in this folder) is finished and its verdict is folded into DECISIONS / the bindings docs (the gc tip, or the insert_many pause).
# RE-PINNED 2026-11-03 (README amendment): JVM ONLY. jvm = the CI wheel of arcadedb-python main 413f54ffe1 (arcadedb-jvm 26.11.1.dev0, engine 26.11.1-SNAPSHOT build b34a11bc75, sha256 below); the native wheel lines below are RETIRED with the old matched pair (not prepared, not pinned, run_ab.sh refuses KINDS with native; the native wheel runs no Python GC inside insert_many, README step 1). The comments below describe earlier pins (history).
# RE-PINNED 2026-10-30 (README amendment): matched dev pair, native = arcadedb 26.11.1.dev0 (bindings 4d012f3114, engine e353330c5c, $BUILD_SCRATCH/native-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl), jvm = arcadedb-jvm (bindings 4d012f3114, engine jars e353330c5c); SRC = $BUILD_SCRATCH/merged-wheels-pair-4d012f3114-e353330c5c. The comments below describe the earlier pin (history).
# TWO wheels, one figure set per wheel; per wheel the arms differ only in (a) what the driver does around insert_many (B: gc.disable() around the call) or (b) the patched file of tree C (arm C: library-side pause).
#   RE-PINNED 2026-10-29 (OPEN-ITEMS #90): both wheels are the merged-main wheels of ~/build-scratch/merged-wheels-pair-4d012f3114-e353330c5c (SOURCE.txt, SHA256SUMS there), import name arcadedb for both; arm C is a MINIMAL diff applied to the wheel's own file (no whole-file overlay).
#   jvm    : arcadedb-jvm 26.11.1.dev0 (py3-none, arcadedb-python main 4d012f3114, engine e353330c5c), JPype1 from the uv cache, run as an unzipped tree on PYTHONPATH (arms A, B, Z: tree jvm-A; arm C: tree jvm-C = hard-linked copy + core.py with the diff applied)
#   native : arcadedb 26.11.1.dev0 (py3-none, GraalVM image linking engine 26.10.2, arcadedb-python main 322be0741e), unzipped tree on PYTHONPATH (arms A, B, Z: tree native-A; arm C: tree native-C = copy + _native/database.py with the diff applied)
BASE=$HOME/build-scratch/python-gc-ingest-ab-413f54ffe1                # new BASE per pin (2026-11-03): the trees, wheel copies, templates and work dirs of the retired pair stay untouched
PYV=3.12
NP=2.5.4                                                  # numpy and JPype are in the uv cache (every study of this laptop runs uv --offline)
JP=1.7.1
JVM_SRC=$HOME/build-scratch/jvm-glue-repin-413f54ffe1/dl/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl   # CI artifact wheel-linux-amd64 of run 41646452646 (Test JVM (arcadedb-jvm), main 413f54ffe1)
JVM_WHEEL=$BASE/wheels/jvm/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
SHA_JVM=1df4d16f396f42edb87bc38349ccd0758e4e5f57e22bef51cfecd2f5b910b255
NATIVE_SRC=$HOME/build-scratch/merged-wheels-pair-4d012f3114-e353330c5c/native/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
NATIVE_WHEEL=$BASE/wheels/native/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
SHA_NATIVE=88bd63d53368a07968d2a62dffda2f079f7f33006cfc45d2408367bff52fd68e
# tree hashes: find . -type f (no .pyc) | sort | xargs sha256sum | sha256sum   (prep.sh prints them as PIN lines when a hash below is empty)
TREE_SHA_jvm_A=134a9fb1a3cec1ce4014d74c17d2fa9bccb7f8d421b359391c574a7b9b38b257
TREE_SHA_jvm_C=7becfb103e9fab814f83110fcdc32d66471675e4083bf474809ef889a68f0188
TREE_SHA_native_A=105adcb14923104fb50e3fa73b958a8e5340b9dc55618815949d48dba7b6e9a4
TREE_SHA_native_C=39c295682f858613085c97cb50a6604ccea02f2ce18ea571b309182ef68651c2
PATCH_jvm=$H/patch/jvm_core.diff                          # arm C of the jvm wheel: this MINIMAL diff is applied (patch) to the wheel's own arcadedb/core.py (SHA256SUMS pins it)
PATCH_native=$H/patch/native_database.diff                # arm C of the native wheel: the same, applied to arcadedb/_native/database.py
PATCH_REL_jvm=arcadedb/core.py
PATCH_REL_native=arcadedb/_native/database.py
tree_of() { case $2 in C) echo "$BASE/x/$1-C";; *) echo "$BASE/x/$1-A";; esac; }   # tree_of KIND ARM
# Heap written as explicit flags (as bindings-profile-20261025 and native-commitsize-ab-laptop-20261025), so that a run under quiet_build's systemd scope and a night run are the same:
JVM_HEAP="-Xmx4g"                                         # jvm: the profile's heap, all arms
ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.8/1024)}' /proc/meminfo)m"   # native: 80% of RAM (GraalVM's default), no -Xms
PROG=$H/gc_ab.py
WORK=${WORK:-$BASE/work}                                 # dry.sh / step1.sh set their own (a run of this study never shares a database path with another: 2026-10-25 step 1 and the first dry run did, and fenced each other)

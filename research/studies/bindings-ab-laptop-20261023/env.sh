# sourced by run_ab.sh / pair_ab.sh / py.sh / prep.sh / dry.sh. REMOVE WHEN: the bindings speed study (README.md here) is finished and its tables are in bindings/python/docs.
# RE-PINNED 2026-11-06 [repin-pair 2f28a328be-a3a5d12457] (README amendment): the RELEASED 26.11.1 pair, native `arcadedb` sha256 3baccb356e5b48425c7d1c7d6f916b3a646a8429cf82ae595bcecdb9e30c8c54, JVM `arcadedb-jvm` sha256 fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934 (PyPI files; bindings tag 26.11.1 2f28a328be, engine a3a5d12457); SRC = $BUILD_SCRATCH/merged-wheels-pair-release-26.11.1. BASE is new (bindings-ab-laptop-pair-release-26.11.1), so no private wheel copy, unzipped tree or cached udf database of the dev pair is reused. The comment lines below describe the earlier pin (history).
# PORTED 2026-10-30 (README amendment): the matched dev pair, import name `arcadedb` for both. native = arcadedb 26.11.1.dev0 (bindings 4d012f3114, engine e353330c5c, $BUILD_SCRATCH/native-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl),
# jvm = arcadedb-jvm 26.11.1.dev0 (bindings 4d012f3114, engine jars e353330c5c, $BUILD_SCRATCH/merged-wheels-4d012f3114/jvm-e353330c5c/arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl). The hashes are those of
# ../wrapper-vs-dsl-load-ab-laptop-20261026/env.sh (the same two files). The arms are APIs inside one package; the two packages are scored separately and never pooled or compared in one ratio.
# prep.sh keeps a private copy of each wheel under $BASE/wheels and unzips each once into $BASE/x/<package>; every run puts that tree on PYTHONPATH (no install).
SRC=$HOME/build-scratch/merged-wheels-pair-release-26.11.1
BASE=$HOME/build-scratch/bindings-ab-laptop-pair-release-26.11.1
JVM_NAME=arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl
NATIVE_NAME=arcadedb-26.11.1-py3-none-manylinux_2_28_x86_64.whl
JVM_FILE=$BASE/wheels/jvm/$JVM_NAME;       JVM_SRC=$SRC/jvm/$JVM_NAME
NATIVE_FILE=$BASE/wheels/native/$NATIVE_NAME; NATIVE_SRC=$SRC/native/$NATIVE_NAME
JVM_SHA=fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934
NATIVE_SHA=3baccb356e5b48425c7d1c7d6f916b3a646a8429cf82ae595bcecdb9e30c8c54
JVM_TREE_SHA=1f633fd7914aa46dd4f3c4922bb88c30bd804563c873fc60b0b5040554f6db74       # find . -type f (no .pyc) | sort | sha256sum | sha256sum
NATIVE_TREE_SHA=501b5235b5f8d5e26a0715ba3cc54fda1fee7748fe2870b784329e02fba74be9
TREE_JVM=$BASE/x/jvm; TREE_NATIVE=$BASE/x/native
PYV=3.12
# Pinned to what the uv cache holds (every study of this laptop runs uv --offline; checked 2026-10-30: import of all six under both trees).
NP=2.5.4; JP=1.7.1; PD=3.1.0; PL=2.1.0; PA=26.0.0; PS=7.2.2    # numpy, JPype1 (JVM package only), pandas, polars, pyarrow, psutil
# Heap = the packages' own defaults. JVM: arcadedb/jvm.py adds -XX:MaxRAMPercentage=50 when no maximum is given. Native: the image's default is 50% of the RAM it sees, which depends on the memory scope, so the equal explicit flag is
# written (as ../wrapper-vs-dsl-load-ab-laptop-20261026/env.sh does). No -Xms. The old 4g BENCH_HEAP of the cp312 study is gone (README amendment).
NATIVE_ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.5/1024)}' /proc/meminfo)m"
PROG=$H/prog

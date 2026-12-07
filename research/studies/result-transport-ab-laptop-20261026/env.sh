# sourced by run_ab.sh / run_one.sh / prep.sh / build_template.sh. REMOVE WHEN: the result-transport-ab-laptop study (README in this folder) is finished and its verdict is folded into the which-package table.
# RE-PINNED 2026-11-14 (README amendment, tools/repin_pair.sh): pair merged-wheels-pair-post2 (bindings 1454809004, engine a3a5d12457), native sha256 f0ee610944707bdc51201ef5d7a0efb491265648ac7baf9d7bab5b480ac9d51e, jvm sha256 20b5ecf30cb4f7a9f6c8809a6e109686b6b957d62799be254f7f20b4cf8614d1; SRC = $BUILD_SCRATCH/merged-wheels-pair-post2. Older comment lines describe the earlier pins (history).
# RE-PINNED 2026-11-06 (README amendment, tools/repin_pair.sh): pair merged-wheels-pair-release-26.11.1 (bindings 2f28a328be, engine a3a5d12457), native sha256 3baccb356e5b48425c7d1c7d6f916b3a646a8429cf82ae595bcecdb9e30c8c54, jvm sha256 fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934; SRC = $BUILD_SCRATCH/merged-wheels-pair-release-26.11.1. Older comment lines describe the earlier pins (history).
# RE-PINNED 2026-11-01 (README amendment, tools/repin_pair.sh): matched dev pair merged-wheels-pair-dd45b53947-e353330c5c (bindings dd45b53947, engine e353330c5c), native sha256 47bea6e473191ab3028c027dcb1f4da57787194b02f179c5187acdb6456f4a09, jvm sha256 2ea69133b1f31cc545ee7f815a67d8f36812cc698b141c60047135f0562a85f6; SRC = $BUILD_SCRATCH/merged-wheels-pair-dd45b53947-e353330c5c. Older comment lines describe the earlier pins (history).
# RE-PINNED 2026-10-30 (README amendment): matched dev pair, native = arcadedb 26.11.1.dev0 (bindings 4d012f3114, engine e353330c5c, $BUILD_SCRATCH/native-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl), jvm = arcadedb-jvm (bindings 4d012f3114, engine jars e353330c5c); SRC = $BUILD_SCRATCH/merged-wheels-pair-4d012f3114-e353330c5c. The comments below describe the earlier pin (history).
# TWO wheels, one per arm, both from ArcadeData/arcadedb-python main head e60a748617 (2026-10-25 22:00 UTC; CI runs JVM 40238118924, native 40238118922, both success; version 26.11.1.dev0; includes #76, the float32 binary tail for every native result batch).
# Both import as `arcadedb`, so every run puts ONE tree on PYTHONPATH. prep.sh keeps a private copy of each wheel in $BASE/wheels (copied from ~/build-scratch/merged-wheels-pair-4d012f3114-e353330c5c/) and unzips it once into $BASE/x/{jvm,native}.
# Arms: A = native wheel (dist arcadedb, GraalVM native-image library, no JVM), B = JVM wheel (dist arcadedb-jvm, JPype, bundled JDK 25, G1), Z = native again (A/A control). Ratios are arm / A, so B/A = JVM / native; score.py also prints native / JVM = A / B.
BASE=$HOME/build-scratch/result-transport-ab-pair-post2
SRC=$HOME/build-scratch/merged-wheels-pair-post2
WHEEL_J=$BASE/wheels/jvm/arcadedb_jvm-26.11.1.post2-py3-none-manylinux_2_28_x86_64.whl; SRC_J=$SRC/jvm/arcadedb_jvm-26.11.1.post2-py3-none-manylinux_2_28_x86_64.whl
SHA_J=20b5ecf30cb4f7a9f6c8809a6e109686b6b957d62799be254f7f20b4cf8614d1
WHEEL_N=$BASE/wheels/native/arcadedb-26.11.1.post2-py3-none-manylinux_2_28_x86_64.whl; SRC_N=$SRC/native/arcadedb-26.11.1.post2-py3-none-manylinux_2_28_x86_64.whl
SHA_N=f0ee610944707bdc51201ef5d7a0efb491265648ac7baf9d7bab5b480ac9d51e
TREE_J=$BASE/x/jvm;    TREE_SHA_J=2d373d7792782504f52404187f64967ea01db5aa4f7b03e1bd9b64ce0089c38d        # find . -type f (no .pyc) | sort | sha256sum | sha256sum
TREE_N=$BASE/x/native; TREE_SHA_N=70d2529fc3093ad6db067ed5b54317837634d66e28163c39de772b0c26327a50
PYV=3.12
NP=2.5.4; JP=1.7.1; PA=26.0.0; PD=3.1.0; PL=2.1.0     # numpy, JPype (JVM arm only), pyarrow, pandas, polars: all in the uv cache (every study of this laptop runs uv --offline); polars 2.1.0 needs polars-runtime-32 2.1.0 (cached)
# HEAP = what users get, no heap flag on the timed runs. JVM wheel: arcadedb/jvm.py adds -XX:MaxRAMPercentage=50 when no maximum heap is given (50% of the RAM the JVM sees, about 15.2 GiB of this laptop's 30.4 GiB), no -Xms, G1.
# Native wheel: arcadedb/_native/lib.py adds -XX:MaximumHeapSizePercent=50 (HEAP_PERCENT = 50, of the RAM the isolate sees; the build before it used GraalVM's 80%) and no -Xms (Serial GC). The percentage follows the memory the process sees, so (as in the commit-size studies) the
# equal explicit flag is written here, 50% of /proc/meminfo MemTotal, so that a night-queue run and a run inside quiet_build's memory scope agree. run_one.sh passes it for the native arms only; each run prints RESULT heap_max_mib.
ISOLATE_ARGS=${RT_ISOLATE_ARGS:-"-Xmx$(awk '/MemTotal/{print int($2*0.5/1024)}' /proc/meminfo)m"}
HEAP_NOTE_J="bindings default -XX:MaxRAMPercentage=50 (no heap flag passed), G1"; HEAP_NOTE_N="explicit $ISOLATE_ARGS = the wheel's default -XX:MaximumHeapSizePercent=50 written out, Serial GC, no -Xms"
WIDTHS="narrow wide vec128 vec768"
RT_ROWS=${RT_ROWS:-1000000}; export RT_ROWS                    # rows of every template; dry runs set 100000 (and RT_COUNTS=1000,10000,100000)
TMPL=${RT_TMPL:-$BASE/template}                               # $TMPL/<width>/db = the template, $TMPL/<width>.sha256 = its directory hash (written by build_template.sh, checked by prep.sh)
PROG=$H/rt_ab.py
WORK=${WORK:-$BASE/work}

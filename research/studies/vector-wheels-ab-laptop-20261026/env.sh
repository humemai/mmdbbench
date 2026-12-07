# sourced by run_ab.sh / run_one.sh / prep.sh. REMOVE WHEN: the vector-wheels-ab-laptop study (README in this folder) is finished and its verdicts are folded into the vector rows of the `which-package` docs page of ArcadeData/arcadedb-python and the #10704 beam-default discussion.
# RE-PINNED 2026-11-06 (README amendment, tools/repin_pair.sh): pair merged-wheels-pair-release-26.11.1 (bindings 2f28a328be, engine a3a5d12457), native sha256 3baccb356e5b48425c7d1c7d6f916b3a646a8429cf82ae595bcecdb9e30c8c54, jvm sha256 fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934; SRC = $BUILD_SCRATCH/merged-wheels-pair-release-26.11.1. Older comment lines describe the earlier pins (history).
# RE-PINNED 2026-11-01 (README amendment, tools/repin_pair.sh): matched dev pair merged-wheels-pair-dd45b53947-e353330c5c (bindings dd45b53947, engine e353330c5c), native sha256 47bea6e473191ab3028c027dcb1f4da57787194b02f179c5187acdb6456f4a09, jvm sha256 2ea69133b1f31cc545ee7f815a67d8f36812cc698b141c60047135f0562a85f6; SRC = $BUILD_SCRATCH/merged-wheels-pair-dd45b53947-e353330c5c. Older comment lines describe the earlier pins (history).
# RE-PINNED 2026-10-30 (README amendment): matched dev pair, native = arcadedb 26.11.1.dev0 (bindings 4d012f3114, engine e353330c5c, $BUILD_SCRATCH/native-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl), jvm = arcadedb-jvm (bindings 4d012f3114, engine jars e353330c5c); SRC = $BUILD_SCRATCH/merged-wheels-pair-4d012f3114-e353330c5c. The comments below describe the earlier pin (history).
# TWO wheels, one per backend, both built from ArcadeData/arcadedb-python main head e60a748617 (2026-10-25 22:00 UTC; CI runs JVM 40238118924, native 40238118922, both success; version 26.11.1.dev0), the same pins as which-package-ab-laptop-20261026:
#   native = dist `arcadedb` (GraalVM native-image library over ctypes, no JVM), JVM = dist `arcadedb-jvm` (JPype on the bundled JDK 25). Both import as `arcadedb`, so a run puts ONE tree on PYTHONPATH.
# Arms: A = native (the reference), B = JVM, Z = native again (the A/A control). Ratios are reported native/JVM (score.py inverts ab.py's B/A).
BASE=$HOME/build-scratch/vector-wheels-ab-pair-release-26.11.1
SRC_MERGED=$HOME/build-scratch/merged-wheels-pair-release-26.11.1            # where the two CI wheels were downloaded and hashed; prep.sh copies them into $BASE/wheels once
JVM_WHEEL_NAME=arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl
NAT_WHEEL_NAME=arcadedb-26.11.1-py3-none-manylinux_2_28_x86_64.whl
JVM_WHEEL=$BASE/wheels/jvm/$JVM_WHEEL_NAME;  JVM_SHA=fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934
NAT_WHEEL=$BASE/wheels/native/$NAT_WHEEL_NAME; NAT_SHA=3baccb356e5b48425c7d1c7d6f916b3a646a8429cf82ae595bcecdb9e30c8c54
JVM_TREE_SHA=1f633fd7914aa46dd4f3c4922bb88c30bd804563c873fc60b0b5040554f6db74      # find . -type f (no .pyc, no __pycache__) | sort | xargs sha256sum | sha256sum (same wheels as which-package-ab-laptop-20261026)
NAT_TREE_SHA=501b5235b5f8d5e26a0715ba3cc54fda1fee7748fe2870b784329e02fba74be9
TREE_JVM=$BASE/x/jvm; TREE_NAT=$BASE/x/native                      # the unzipped wheels; PYTHONPATH of every run
WHEEL_ID="jvm $JVM_SHA native $NAT_SHA arms ABZH (H = native with ARCADEDB_VECTOR_PROVIDER=native)"   # amendment 2026-10-30: a run started on three arms is refused
PYV=3.12
NP=2.5.4                                                           # numpy and JPype come from the uv cache: every study of this laptop runs uv --offline
JP=1.7.1                                                           # JPype1 for the JVM arm only; the native arms have no JPype
# DATA: the 128-d units use the first N rows of SIFT1M (sift_train.npy, EUCLIDEAN) and the first 2,300 rows of sift_test.npy as queries (the same files as vector-default-recall-20261024); 768-d and 1536-d use a seeded clustered generator inside vec.py.
# The two .npy files are pinned by data.sha256 in this folder (written by dry.sh inside quiet_build the first time; prep.sh refuses to run without it and checks it; SHA256SUMS then pins data.sha256 itself).
SIFT_DIR=~/bench-data/dense1m
# HEAP. JVM arm: the wheel's own default (arcadedb/jvm.py adds -XX:MaxRAMPercentage=50, G1, no -Xms), NO flag. Native arms: the wheel's own default is -XX:MaximumHeapSizePercent=50 of the memory the isolate sees (arcadedb/_native/lib.py HEAP_PERCENT);
# that is written here as the equal explicit -Xmx (50% of MemTotal) so a run from the night queue and a run under quiet_build's systemd scope agree (addendum 3e; the same idea as native-commitsize-ab's env.sh, there with 80% = GraalVM's default, here with the wheel's 50%).
# Every run prints the heap it got (INFO heap_max_mib) and score.py marks the study WEAK if the kept runs of one backend did not all get the same maximum heap. Dry runs under quiet_build's scope use EXTRA_JVM / EXTRA_NATIVE (equal explicit caps, dry runs only).
NATIVE_XMX_MIB=$(awk '/MemTotal/{print int($2*0.5/1024)}' /proc/meminfo)
HEAP_NOTE="JVM: bindings default -XX:MaxRAMPercentage=50 (G1), no flag; native: wheel default 50% of RAM (Serial GC) written as the equal explicit -Xmx${NATIVE_XMX_MIB}m (ARCADEDB_NATIVE_ISOLATE_ARGS)"
PROG=$H/vec.py
WORK=${WORK:-$BASE/work}
UNITS_ALL="vec128 vec768 vec1536"   # vec128m (1M x 128-d) dropped 2026-10-30 (README amendment): million-row cells go to mini (OPEN-ITEMS #76)

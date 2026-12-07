# sourced by run_ab.sh / run_one.sh / prep.sh. REMOVE WHEN: the which-package-ab-laptop study (README in this folder) is finished and its verdicts are folded into the `which-package` docs page of ArcadeData/arcadedb-python (bindings/python docs, which-package.adoc).
# RE-PINNED 2026-10-30 (README amendment): matched dev pair, native = arcadedb 26.11.1.dev0 (bindings 4d012f3114, engine e353330c5c, $BUILD_SCRATCH/native-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl), jvm = arcadedb-jvm (bindings 4d012f3114, engine jars e353330c5c); SRC = $BUILD_SCRATCH/merged-wheels-pair-4d012f3114-e353330c5c. The comments below describe the earlier pin (history).
# SUPERSEDED by the README amendment 2026-10-30 (the matched dev pair (bindings 4d012f3114, engine e353330c5c)); originally: TWO wheels, one per backend, both built from ArcadeData/arcadedb-python main head e60a748617 (2026-10-25 22:00 UTC; CI runs JVM 40238118924, native 40238118922, both success; version 26.11.1.dev0):
#   native = dist `arcadedb` (GraalVM native-image library over ctypes, no JVM), JVM = dist `arcadedb-jvm` (JPype on the bundled JDK 25). Both import as `arcadedb`, so a run puts ONE tree on PYTHONPATH.
# Arms: A = native (the reference), B = JVM, Z = native again (the A/A control). Ratios are reported native/JVM (score.py inverts ab.py's B/A).
BASE=$HOME/build-scratch/which-package-ab
SRC_MERGED=$HOME/build-scratch/merged-wheels-pair-4d012f3114-e353330c5c            # where the two CI wheels were downloaded and hashed; prep.sh copies them into $BASE/wheels once
JVM_WHEEL_NAME=arcadedb_jvm-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
NAT_WHEEL_NAME=arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
JVM_WHEEL=$BASE/wheels/jvm/$JVM_WHEEL_NAME;  JVM_SHA=a829d465dacd387ef78def80fb96311be8e5277047f367f6a9ef9fbb623943d1
NAT_WHEEL=$BASE/wheels/native/$NAT_WHEEL_NAME; NAT_SHA=88bd63d53368a07968d2a62dffda2f079f7f33006cfc45d2408367bff52fd68e
JVM_TREE_SHA=c763f5ab659672cff7b5f14bf20ca30b48aebf82f574e81060d176ce5fe30a09      # find . -type f (no .pyc, no __pycache__) | sort | xargs sha256sum | sha256sum
NAT_TREE_SHA=105adcb14923104fb50e3fa73b958a8e5340b9dc55618815949d48dba7b6e9a4
TREE_JVM=$BASE/x/jvm; TREE_NAT=$BASE/x/native                      # the unzipped wheels; PYTHONPATH of every run
WHEEL_ID="jvm $JVM_SHA native $NAT_SHA"
PYV=3.12
NP=2.5.4                                                           # numpy (ingest_docs vectors only) and JPype come from the uv cache: every study of this laptop runs uv --offline
JP=1.7.1                                                           # JPype1 for the JVM arm only; the native arms have no JPype
# HEAP = each wheel's OWN DEFAULT, no heap flag is passed on timed runs. JVM: arcadedb/jvm.py adds -XX:MaxRAMPercentage=50 (G1, no -Xms) when nothing sets a maximum heap. Native: arcadedb/_native/lib.py adds
# -XX:MaximumHeapSizePercent=50 (HEAP_PERCENT) of the memory the isolate sees (Serial GC, no -Xms). Both therefore follow the RAM they see; every run prints the heap it got (RESULT heap_max_mib) and score.py
# marks the study WEAK if the kept runs of one backend did not all get the same maximum heap. Dry runs under quiet_build's memory scope see the scope's limit (EXTRA_JVM / EXTRA_NATIVE exist for dry runs only).
HEAP_NOTE="JVM: bindings default -XX:MaxRAMPercentage=50 (G1); native: wheel default -XX:MaximumHeapSizePercent=50 (Serial GC); no heap flag passed"
PROG=$H/wb.py
WORK=${WORK:-$BASE/work}
UNITS_ALL="cold oltp_s oltp_m oltp_l sqlg_s sqlg_m sqlg_l ingest_docs ingest_graph conc_m conc_l long_m"

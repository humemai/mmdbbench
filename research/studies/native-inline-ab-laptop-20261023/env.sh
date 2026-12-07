# sourced by run_ab.sh / prep.sh. REMOVE WHEN: the native-inline-ab-laptop study (README in this folder) is finished and its ratios are posted on the dev2 release issue.
# Arms: A = published preview wheel arcadedb-embedded-native 26.10.2.dev1 (PyPI), B = the native-inline build of the same version (CI run 39807672763 of branch native-inline, artifact
# native-wheel-linux-x86_64): same bindings, same libjvector, same engine; only libarcadedb.so differs (jvector scalar -H:PriorityForceInline). Ratio B/A < 1 = native-inline is faster.
# Both wheels carry the version 26.10.2.dev1, and uv caches installs by name and version, so the wheels are unzipped (prep.sh) and each arm runs from its own tree on PYTHONPATH
# (the wheel has no dependency except numpy for the vector API); the wheel hashes and the tree hashes are pinned and checked at every start.
BASE=$HOME/build-scratch/native-inline-ab
WHEEL_A=$BASE/wheels/dev1/arcadedb_embedded_native-26.10.2.dev1-py3-none-manylinux_2_34_x86_64.whl
WHEEL_B=$BASE/wheels/inline/arcadedb_embedded_native-26.10.2.dev1-py3-none-manylinux_2_34_x86_64.whl
TREE=$BASE/x                                              # $TREE/A, $TREE/B: the unzipped wheels
TREE_SHA_A=d30480214e486880b7cfdffab8d26e31dafce4262dcde2dc67e6d61531303b84   # find . -type f (no .pyc) | sort | sha256sum | sha256sum
TREE_SHA_B=9547baa09ec846832fff0e76da9f7d980909aa066a050d571e69ee55bb53b8f0
PYV=3.12
NP=2.5.0
ISOLATE_ARGS="-Xmx4g"        # equal isolate heap for both arms (the wheel's own default is not used)
ALIAS=$H/../native-ab-laptop-20261022/alias              # sitecustomize.py: import arcadedb_embedded returns the installed arcadedb_native (the workload scripts import arcadedb_embedded)
VEC=$H/../native-spike-20261021/vc7.py                   # vector workload: 100k x 128-d, row inserts, LSM_VECTOR build, 1000 searches (prints LOAD_S BUILD_S SEARCH_S)
PROBE=$H/../native-ab-laptop-20261022/probe.py           # sql workload: 1M rows, group by / order by / filter, 5 passes, warm = pass 5 (RESULT lines, CHECK ok sql against numpy)
WORK=$BASE/work
export BENCH_WORK=$WORK/probe

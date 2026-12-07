# sourced by run_ab.sh. REMOVE WHEN: the native-compat-ab-laptop study (native-preview-20261022/README.md, "ab.py score") is finished and its ratios are posted on #10581/#10624.
# Arms: A = x86-64-v3 image (reference), B = -march=compatibility image (the shipped one); ratio B/A > 1 = compatibility is slower. A/A control = compatibility against compatibility.
# Both images are built from one commit (GraalVM CE 25.4.4.1.1, -O2, engine 26.10.2); their hashes and the two probe scripts are in SHA256SUMS (checked at every start).
LIB_COMPAT=$HOME/build-scratch/native-lib/preview/libarcadedb.so
LIB_V3=$HOME/build-scratch/native-lib/preview-v3/libarcadedb.so
SPIKE=$H/../native-spike-20261021                                  # vc7.py (vec) and nonvec/nv.py (oltp, sql): the workloads of the contaminated pass, same files (hashes pinned)
PY=$HOME/repos/humemai/arcadedb-embedded-python/.venv/bin/python   # Python 3.12.13, numpy 2.5.0 (recorded in arms.txt)
WT=$HOME/build-scratch/wt-native-preview                           # worktree whose bindings/python/src is the Python side of both arms (PYTHONPATH)
WT_SRC_TREE=8d590fe515c2822d6625cbe70d196cdb7f357841               # git tree hash of $WT/bindings/python/src at HEAD (67e7d7ed14); the working tree there must have no change under that path
export PYTHONPATH=$WT/bindings/python/src ARCADEDB_BACKEND=native ARCADEDB_NATIVE_SKIP_CPU_CHECK=1
WORK=$HOME/build-scratch/native-compat-ab-work                     # database directories, one per set and arm, wiped by the workload at every run

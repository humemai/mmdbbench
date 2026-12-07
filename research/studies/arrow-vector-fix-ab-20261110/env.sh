# sourced by run_ab.sh, run_one.sh, prep.sh, verify_fix_tree.sh, smoke.sh. REMOVE WHEN: the arrow-vector-fix-ab study (README.md here) is finished and its verdict is folded into the post1/post2 release record and the #347 thread.
# JVM wheel only. Arm A (and Z = A again) = the RELEASED 26.11.1 JVM wheel, pinned by sha256 and by tree hash (the same wheel and pins as the matched-durability probe);
# arm B = the FIX tree: the post1 candidate-4 JVM tree (jars, jre, _version.py) with only the python files of ArcadeData/arcadedb-python perf/jvm-arrow-vector-conversion at commit 9914e93 in front of it (DECISIONS #312).
# A is unpacked from its wheel by prep.sh into this study's own folder under ~/build-scratch; B is COPIED by prep.sh from the fix agent's tree (SRC_B) into the same folder, so a later sync of SRC_B cannot change an arm here. Both are pinned by tree hash.
H_ENV=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
BASE=${FIX_BASE:-$HOME/build-scratch/arrow-vector-fix-ab-20261110}
WHL_A=$HOME/build-scratch/merged-wheels-pair-release-26.11.1/jvm/arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl
SHA_A=fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934
TREE_SHA_A=1f633fd7914aa46dd4f3c4922bb88c30bd804563c873fc60b0b5040554f6db74   # glue_tree_sha() below; the pin of the same wheel in the matched-durability probe and in the post1 study (re-checked 2026-11-10 on the probe's unpacked tree)
FIX_COMMIT=9914e9350ed3e578039499ce4e41b1099ed5789a   # ArcadeData/arcadedb-python, branch perf/jvm-arrow-vector-conversion (pushed to origin), "perf: a float32 vector column of insert_arrow and insert_dataframe crosses as one matrix on the JVM wheel"
FIX_REPO=${FIX_REPO:-$HOME/repos/humemai/arcadedb-python}
SRC_B=${FIX_SRC_B:-$HOME/build-scratch/wt-vecconv-tree}   # a plain copy of the post1 candidate-4 JVM tree with only the python files replaced by the fix's (synced to 9914e93 by the fix agent's sync_tree.sh)
TREE_SHA_B=f31aab3890c45279d2bfd422dc438a61b6fef6369508c77ced2af2284eb20785   # glue_tree_sha of SRC_B, computed 2026-11-10 14:23 KST; the candidate-4 tree it was made from is 01845e6e3e59f7581ffd771e2ff3ddb677eaa080b18f4d4c9768cb1e39d4614b (diff -rq: arcadedb/dataframe.py is the only file that differs)
PYV=3.12; NP=2.5.4; PA=26.0.0; PD=3.1.0; JP=1.7.1   # numpy, pyarrow, pandas, JPype1: all in the uv cache (every study of this laptop runs uv --offline)
HEAP_NOTE_J="bindings default -XX:MaxRAMPercentage=50 (no heap flag passed), G1"
WORK=${FIX_WORK:-$BASE/work}
PROG=$H_ENV/glue_dur.py
# unit table: UNIT:ARMS (ARMS = ABZ with the A/A control). One unit = one WAL regime; the regime is forced inside the process (glue_dur.py) and through ARCADEDB_JVM_ARGS (run_one.sh). No as-shipped anchor in this study (README section 3).
UNITS_GATING="j_dur_on:ABZ j_dur_off:ABZ"
UNITS_CONTROL=""
UNITS_CONFOUNDED=""
UNITS_INFO=""
glue_tree_sha() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }   # find . -type f (no .pyc) | sort | sha256sum | sha256sum, as in the probe

# sourced by run_ab.sh, run_one.sh, prep.sh, smoke.sh. REMOVE WHEN: the arrow-vertex-durability-matched study (README.md here) is finished and its verdict is folded into the post1 release record and the #335 thread.
# JVM wheel only. Arm A (and Z = A again) = the RELEASED 26.11.1 JVM wheel, pinned by sha256 and by tree hash; arm B = the post1 CANDIDATE-4 JVM wheel (the one of the post1 glue A/B, candidate.env there), pinned the same way.
# The wheels are unpacked by prep.sh into this study's own folder under ~/build-scratch (the post1 study's trees are never touched or reused: a re-prep of that study cannot change an arm here).
H_ENV=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
BASE=${DUR_BASE:-$HOME/build-scratch/arrow-vertex-durability-matched-20261110}
WHL_A=$HOME/build-scratch/merged-wheels-pair-release-26.11.1/jvm/arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl
SHA_A=fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934
TREE_SHA_A=1f633fd7914aa46dd4f3c4922bb88c30bd804563c873fc60b0b5040554f6db74   # find . -type f (no .pyc) | sort | sha256sum | sha256sum; the pin of the same wheel in the post1 study (env.sh there)
WHL_B=$HOME/build-scratch/post1-candidate-4/jvm/arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl   # byte-identical to the file named .post1 (uv refuses that name for a 26.11.1 metadata wheel); the study unpacks it and never installs it
SHA_B=7cc571062a665b747c541e9d1eacec6b49e5aee7ea0e3629980195a83046f171
TREE_SHA_B=01845e6e3e59f7581ffd771e2ff3ddb677eaa080b18f4d4c9768cb1e39d4614b   # read from x/B-jvm.treesha of the post1 study (candidate-4), 2026-11-10
PYV=3.12; NP=2.5.4; PA=26.0.0; PD=3.1.0; JP=1.7.1   # numpy, pyarrow, pandas, JPype1: all in the uv cache (every study of this laptop runs uv --offline)
HEAP_NOTE_J="bindings default -XX:MaxRAMPercentage=50 (no heap flag passed), G1"
WORK=${DUR_WORK:-$BASE/work}
PROG=$H_ENV/glue_dur.py
# unit table: UNIT:ARMS (ARMS = ABZ with the A/A control, AB without). One unit = one WAL regime; the regime is forced inside the process (glue_dur.py) and through ARCADEDB_JVM_ARGS (run_one.sh).
UNITS_GATING="j_dur_on:ABZ j_dur_off:ABZ"
UNITS_CONTROL=""
UNITS_CONFOUNDED="j_dur_asis:AB"
UNITS_INFO=""
glue_tree_sha() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }

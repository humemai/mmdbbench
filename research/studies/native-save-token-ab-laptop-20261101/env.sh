# sourced by run_ab.sh / run_one.sh / prep.sh / dry.sh / release.sh. REMOVE WHEN: the native-save-token-ab-laptop study (README in this folder) is finished and its verdict is posted on the ArcadeData/arcadedb-python issue and PR of the save() lost-update fix and folded into DECISIONS.
# Arms: A = the native wheel of main dd45b53947 (matched pair, engine e353330c5c, -O3), B = the native wheel of the local commit 8e11677 (branch fix/native-save-version: record meta carries a CRC32C token, save goes through arcadedb_n_rec), same engine and toolchain; Z = A again (the A/A control).
BASE=$HOME/build-scratch/native-save-token-ab
WHEEL_A=$HOME/build-scratch/native-dd45b53947-e353330c5c/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
SHA_WHEEL_A=47bea6e473191ab3028c027dcb1f4da57787194b02f179c5187acdb6456f4a09
WHEEL_B=$HOME/build-scratch/native-save-token-8e11677/dist/arcadedb-26.11.1.dev0-py3-none-manylinux_2_28_x86_64.whl
# SHA_WHEEL_B, TREE_SHA_A, TREE_SHA_B (find . -type f (no .pyc) | sort | sha256sum | sha256sum, of the unzipped wheel) and DB_MANIFEST come from pinned.env, written ONCE by `PIN=1 bash prep.sh` after the native wheel passed 04-verify.sh (the wheel does not exist yet when this study is written)
[ -s "$(dirname "${BASH_SOURCE[0]}")/pinned.env" ] && . "$(dirname "${BASH_SOURCE[0]}")/pinned.env"
TREE_A=$BASE/x/armA
TREE_B=$BASE/x/armB
DBS=$BASE/db                       # docs_small/ docs_medium/ graph/ (build_dbs.py with tree A, cores 8-15), copied to the arm's work directory for every run
PYV=3.12
NP_=2.5.4                          # numpy pin (NP is the op-count variable of read_cost.py)
ISOLATE_ARGS="-Xmx$(awk '/MemTotal/{print int($2*0.8/1024)}' /proc/meminfo)m"   # GraalVM's default (80% of RAM) as an explicit flag, as in native-commitsize-ab: a run under quiet_build and a queue run are the same
PROG=$H/read_cost.py
WORK=$BASE/work

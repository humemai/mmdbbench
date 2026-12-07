# sourced by run_ab.sh / run_one.sh / prep.sh / build_dbs.sh / dry.sh. REMOVE WHEN: the vecparam-107-ab-laptop study (README in this folder) is finished and its verdict is on ArcadeData/arcadedb-python#107 (or the PR is closed).
# FOUR CI wheels, linux x86_64, pure py3-none (manylinux_2_28), each pinned by sha256 in ITS OWN uv project (projects/<kind>-<side>/pyproject.toml + uv.lock, which also holds the wheel hash; the venv lives in $BASE/venv/<kind>-<side>):
#   side A = BASE = ArcadeData/arcadedb-python main 40ce107 (= the merge base of PR #107), side B = HEAD = PR #107 head e4840cc (branch fix/106-query-vector-buffer).
# Runs use `uv run --frozen --offline --project projects/<kind>-<side> python -I vp.py ...`; never pip, never uv pip, never the system python.
BASE=$HOME/build-scratch/vecparam-107-ab
PROJ=$H/projects; VENV=$BASE/venv
# jvm-base: CI run 40447464163 (push, main 40ce107, workflow "Test JVM (arcadedb-jvm)") artifact wheel-linux-amd64
SHA_JVM_BASE=7c744fef3c6e75edc6c209316a1eccf2be10e25d44ebc602cde88b83b3fff7f4
# jvm-head = OVERLAY (overlay_jvm_head.sh, 2026-10-28): the JVM BASE wheel (run 40447464163) with ONLY the PR head's two Python files (arcadedb/type_conversion.py, arcadedb/_native/codec.py) from CI run 40530399463 (artifact wheel-linux-amd64, sha256 2b1d295d4b08eba0638a447d24b64d02c365f53b97c5c3bfd399144dd992a3d9, kept in wheels/jvm-head-ci/),
# repacked with `uvx wheel pack`: the jars are byte-identical to the base wheel's (the CI head wheel carried other engine/server/micrometer jars). Do not rebuild: the zip is not byte-reproducible, a rebuild changes this pin.
SHA_JVM_HEAD=3538a0fdb64c87b6bdfe648b71f167151d74c50248398c4303ac822ed27c6b80
# native-base: CI run 40446466687 (schedule, main f9758ad; main at 40ce107 ran no native workflow, the two commits between differ in docs and README only) artifact native-wheel-linux-x86_64
SHA_NATIVE_BASE=6ca29c270bf21146ff2156c20a94e076984de6b52f8427af03c76f4032488e5e
# native-head: CI run 40530399415 (pull_request, head e4840cc) artifact native-wheel-linux-x86_64
SHA_NATIVE_HEAD=f54ba53409c37a1e7ad70852ba3c6d766c1080de8e03d1c9ae4131358d092080
WHEELS_NOTE="jvm-base run 40447464163 / jvm-head = base wheel + PR head python files (CI run 40530399463) / native-base run 40446466687 (f9758ad) / native-head run 40530399415"
# DATA: the vector-quant screen's cells, first 100,000 rows of base.npy (the files ARE the first 100,000), q.npy = 1000 held-out queries; pinned by data.sha256 (written by build_dbs.sh the first time).
VP_DATA=$HOME/build-scratch/vector-quant-screen/data; export VP_DATA
DIMS="1536 256"
DBDIR=$BASE/db                                  # $DBDIR/<kind><dim>: built ONCE untimed by the BASE wheel of the kind, opened read-only by both sides (db.pins holds their signatures)
# FORMS. A treated form is one the PR changes; a control is one it must not change.
JVM_FORMS="pos_list named_list named_f64 ctl_pos_f32 ctl_pos_f64"
NATIVE_FORMS="pos_list32 named_list32 ctl_pos_list64 ctl_pos_f32"
UNITS=""; for d in $DIMS; do for f in $JVM_FORMS; do UNITS="$UNITS jvm$d-$f"; done; for f in $NATIVE_FORMS; do UNITS="$UNITS native$d-$f"; done; done
# HEAP: JVM = the wheel's default (-XX:MaxRAMPercentage=50, G1, no flag); native = the wheel's default 50% written as the equal explicit -Xmx (as vector-wheels-ab). Dry runs: equal explicit EXTRA_JVM / EXTRA_NATIVE.
NATIVE_XMX_MIB=$(awk '/MemTotal/{print int($2*0.5/1024)}' /proc/meminfo)
HEAP_NOTE="JVM: bindings default -XX:MaxRAMPercentage=50 (G1), no flag; native: wheel default 50% of RAM written as the equal explicit -Xmx${NATIVE_XMX_MIB}m"
PROG=$H/vp.py
WORK=${WORK:-$BASE/work}

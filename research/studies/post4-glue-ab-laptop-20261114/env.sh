# sourced by run_ab.sh, run_one.sh, prep.sh, dry.sh. REMOVE WHEN: the post4-glue-ab-laptop study (README.md here) is finished and its verdict is folded into the post4 release record.
# Arm A (and Z = A again) = the RELEASED 26.11.1.post3 wheel of each backend, pinned by sha256 (the PyPI files, digests read from the PyPI JSON of each project on 2026-11-14: arcadedb and arcadedb-jvm 26.11.1.post3);
# arm B = the post4 CANDIDATE wheel of each backend. Two ways to fill B, never mixed in one OUT:
#   (1) the INTEGRATION run: the six GLUE_B_* lines below, filled by the owner when the CI-built wheels of the post4 integration commit exist (exactly the post3 study's lines);
#   (2) a PER-CANDIDATE run: `GLUE_CAND=390 bash run_ab.sh` sources cand/390.env (the same six lines for ONE candidate branch, only the backends that PR changes, plus GLUE_CAND_PRS and UNITS), so the PR is judged alone.
# Every FILL_ME makes run_ab.sh refuse to start (exit 4). env.sh is not in SHA256SUMS because of that edit; run_ab.sh writes its sha256 into OUT/arms.txt.
H_ENV=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
BASE=${GLUE_BASE:-$HOME/build-scratch/post4-glue-ab-20261114${GLUE_CAND:+-c$GLUE_CAND}}
SRC_A=${GLUE_SRC:-$HOME/build-scratch/post3-published}                         # the verified PyPI downloads of 2026-11-14 (fetch.sh there checks the sha256 against the PyPI metadata): native/ and jvm/ subfolders
glue_pick() { local p; for p in "$@"; do [ -f "$p" ] && { echo "$p"; return; }; done; echo "$1"; }
WHL_A_native=$(glue_pick "$SRC_A/native/arcadedb-26.11.1.post3-py3-none-manylinux_2_28_x86_64.whl")
WHL_A_jvm=$(glue_pick "$SRC_A/jvm/arcadedb_jvm-26.11.1.post3-py3-none-manylinux_2_28_x86_64.whl")
SHA_A_native=c695bb319c2615d43a93ba23deabf25a4364f8ef3a4dae5498b543b0f8c6d797   # PyPI arcadedb 26.11.1.post3 (SOURCE_COMMIT 55b427a51d2e0b7a6c8c4a95c97c06ded38fb10d, engine 26.11.1)
SHA_A_jvm=15536d1a172166fa79066b29a423d460d4c5376c3eebde924020de9d966446c7      # PyPI arcadedb-jvm 26.11.1.post3
TREE_SHA_A_native=b0dfb0a00366ae800d4ea2b1f901450fe5e24b581373a580d5f7f61cde0d7e40   # find . -type f (no .pyc) | sort | sha256sum | sha256sum, computed 2026-11-14 from the unpacked published wheel
TREE_SHA_A_jvm=45d6a1e3203b1a3d26badf47cbc7529032380d2d9385145ed0df08c7ff8e83c3
# AMENDMENT 6 (2026-11-14, README): the A arm of the NATIVE family is the CI-BUILT post3 wheel, not the PyPI file. Two native wheels built from the SAME commit 55b427a differ in speed on the single-record UPDATE path (mini rebuild-variant study
# bisect-mini-ab2-20261114, 20 clean pairs, OPEN-ITEMS 167): against published 26.11.1 the CI build (Test native run 43520464492) is 0.976, the PyPI post3 file 1.323, the PyPI post2 file 1.390. The PyPI file is a slow build draw; the post3 gate measured the CI build.
# One native A (and Z) for every native run (each native per-candidate run, the integration run, an A/A); the JVM A stays the PyPI file (jars, no AOT variance). GLUE_A_NATIVE=published selects the PyPI file again (the first A/A study ran with it on both sides).
WHL_A_native_published=$WHL_A_native; SHA_A_native_published=$SHA_A_native; TREE_SHA_A_native_published=$TREE_SHA_A_native
if [ "${GLUE_A_NATIVE:-ci}" = published ]; then
  A_NATIVE_NOTE="the PUBLISHED (PyPI) post3 wheel (GLUE_A_NATIVE=published)"
else
  WHL_A_native=$(glue_pick "$HOME/build-scratch/post3-ci-gate/native/arcadedb-26.11.1.post3-py3-none-manylinux_2_28_x86_64.whl" "$HOME/build-scratch/native-update-bisect-20261114/src/ci-post3-run43520464492/arcadedb-26.11.1.post3-py3-none-manylinux_2_28_x86_64.whl")
  SHA_A_native=c0ac931747cde1ec58bbc50be27c5fb9b116da2129bd7849cf017c2a60a494f8     # the CI-built wheel of Test native run 43520464492 (commit 55b427a51d2e0b7a6c8c4a95c97c06ded38fb10d); same sha256 in the post3 gate and in native-update-bisect-20261114/env.sh
  TREE_SHA_A_native=5117dbd849af095537600352d22ca48072abb36de784b4ffc5f93483a027aa23   # same function as the published tree hash; equal to x/B-native.treesha of the post3 gate study and to TREE_SHA_P3CI of the bisect study
  A_NATIVE_NOTE="the CI-BUILT post3 wheel (Test native run 43520464492, commit 55b427a51d2e0b7a6c8c4a95c97c06ded38fb10d)"
fi
PYV=3.12; NP=2.5.4; PA=26.0.0; PD=3.1.0; JP=1.7.1   # numpy, pyarrow, pandas, JPype1 (JVM arms only): the versions of the post3 study; dry.sh runs them with --offline, so a version missing from the uv cache fails there, not at night
# HEAP = what users get: JVM wheel default (MaxRAMPercentage=50, G1); native isolate the equal explicit flag, 50% of MemTotal (the wheel's default written out, Serial GC, no -Xms), so a night run and a run under quiet_build agree.
# THE CELLS' DURABILITY CLASS: the paper cells run the relaxed class and pass -Darcadedb.txWalFlush=0 explicitly (bench_common.arcade_jvm_args), so the native isolate gets it too and the JVM arms get it as a JVM argument (ARCADEDB_JVM_ARGS).
ISOLATE_ARGS=${GLUE_ISOLATE_ARGS:-"-Xmx$(awk '/MemTotal/{print int($2*0.5/1024)}' /proc/meminfo)m -Darcadedb.txWalFlush=0"}
JVM_EXTRA_ARGS=${GLUE_JVM_ARGS:-"-Darcadedb.txWalFlush=0"}
HEAP_NOTE_J="bindings default -XX:MaxRAMPercentage=50 (no heap flag passed), G1, $JVM_EXTRA_ARGS"; HEAP_NOTE_N="explicit $ISOLATE_ARGS = the wheel's default -XX:MaximumHeapSizePercent=50 written out, Serial GC, no -Xms, txWalFlush=0 as the cells"
WORK=${GLUE_WORK:-$BASE/work}
PROG=$H_ENV/post4_ab.py
# units, all with the A/A control (arms ABZ): UNIT:ARMS. Figures, roles and PRs are in figures.tsv (printed from post4_ab.py); README section 2.
UNITS_ALL="n_g_l1:ABZ j_g_l1:ABZ n_g_l2:ABZ j_g_l2:ABZ n_g_e2:ABZ j_g_e2:ABZ n_g_l3:ABZ j_g_l3:ABZ n_gb:ABZ j_gb:ABZ n_col:ABZ j_col:ABZ n_sv:ABZ j_sv:ABZ n_count:ABZ n_async:ABZ n_rep:ABZ n_vidx:ABZ j_im:ABZ j_rid:ABZ j_ne:ABZ j_ctl:ABZ"
UNITS=$UNITS_ALL
BACKENDS="native jvm"; GLUE_CAND_PRS=""

# ---- THE CANDIDATE of the integration run (owner fills these six lines; nothing else in this file changes) ----
GLUE_B_NATIVE_WHL=FILL_ME      # absolute path of the CI-built native candidate wheel (arcadedb-*.whl, built by CI from the post4 integration commit, never an untagged moving main)
GLUE_B_NATIVE_SHA256=FILL_ME   # sha256 of that file
GLUE_B_JVM_WHL=FILL_ME         # absolute path of the CI-built JVM candidate wheel (arcadedb_jvm-*.whl; a dispatch build names its version 26.11.1, the sha256 is the identity)
GLUE_B_JVM_SHA256=FILL_ME      # sha256 of that file
GLUE_B_COMMIT=FILL_ME          # the bindings candidate commit (full SHA) both wheels were built from; recorded in OUT/arms.txt
GLUE_B_CI_RUNS=FILL_ME         # the two CI run URLs, space separated, native first; recorded in OUT/arms.txt
# ---- end of the candidate lines ----
if [ -n "${GLUE_CAND:-}" ]; then   # a per-candidate run: cand/<PR>.env sets the same six lines for ONE branch, BACKENDS, GLUE_CAND_PRS and UNITS (get_candidate.sh writes it)
  [ -f "$H_ENV/cand/$GLUE_CAND.env" ] || { echo "env.sh: no $H_ENV/cand/$GLUE_CAND.env (run get_candidate.sh $GLUE_CAND)" >&2; return 1 2> /dev/null || exit 1; }
  . "$H_ENV/cand/$GLUE_CAND.env"
fi
glue_vars() { local be v="GLUE_B_COMMIT GLUE_B_CI_RUNS"; for be in $BACKENDS; do v="$v GLUE_B_${be^^}_WHL GLUE_B_${be^^}_SHA256"; done; echo "$v"; }
GLUE_VARS=$(glue_vars)

glue_fill_check() { # prints one line per variable that is still FILL_ME or empty; returns 1 when there is any
  local k bad=0
  for k in $GLUE_VARS; do
    case "${!k:-}" in ''|*FILL_ME*) echo "env.sh: $k is still FILL_ME (the candidate wheels are not pinned)"; bad=1;; esac
  done
  return $bad
}
glue_candidate_check() { # FILL_ME first; then a wheel file that is missing, a sha256 that does not match, a candidate that is the released file; one problem per line, returns 1 when there is any
  local be W S A bad=0
  glue_fill_check || return 1
  for be in $BACKENDS; do
    W=GLUE_B_${be^^}_WHL; S=GLUE_B_${be^^}_SHA256
    [ -f "${!W}" ] || { echo "$W: no such file ${!W}"; bad=1; continue; }
    [ "$(sha256sum "${!W}" | cut -d' ' -f1)" = "${!S}" ] || { echo "$W: sha256 of ${!W} is not $S (${!S})"; bad=1; continue; }
    A=SHA_A_$be
    [ "${!S}" != "${!A}" ] || { echo "$W is the released post3 file (same sha256), not a candidate"; bad=1; }
    [ "$be" != native ] || [ "${!S}" != "$SHA_A_native_published" ] || { echo "$W is the published (PyPI) post3 file, not a candidate"; bad=1; }
  done
  return $bad
}
glue_tree_sha() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }

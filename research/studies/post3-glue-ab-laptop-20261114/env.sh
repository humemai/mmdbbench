# sourced by run_ab.sh, run_one.sh, prep.sh, dry.sh. REMOVE WHEN: the post3-glue-ab-laptop study (README.md here) is finished and its verdict is folded into the post3 release record.
# Arm A (and Z = A again) = the RELEASED 26.11.1.post2 wheel of each backend, pinned by sha256 (PyPI files); arm B = the post3 CANDIDATE wheel of each backend: the six GLUE_B_* lines below are the ONLY lines the owner edits,
# when the CI-built candidate exists. Every FILL_ME makes run_ab.sh refuse to start (exit 4). env.sh is not in SHA256SUMS because of that edit; run_ab.sh writes its sha256 into OUT/arms.txt.
H_ENV=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
BASE=${GLUE_BASE:-$HOME/build-scratch/post3-glue-ab-20261114}
SRC_A=${GLUE_SRC:-$HOME/build-scratch/merged-wheels-pair-post2}                # the pair assembled 2026-11-14 (SOURCE.txt there): native/ and jvm/ subfolders
SRC_A_FALLBACK=$HOME/build-scratch/post2-smoke-20261110/wheels                # the first local copies of the two PyPI files (flat folder), used only when the pair folder lacks the file
glue_pick() { local p; for p in "$@"; do [ -f "$p" ] && { echo "$p"; return; }; done; echo "$1"; }
WHL_A_native=$(glue_pick "$SRC_A/native/arcadedb-26.11.1.post2-py3-none-manylinux_2_28_x86_64.whl" "$SRC_A_FALLBACK/arcadedb-26.11.1.post2-py3-none-manylinux_2_28_x86_64.whl")
WHL_A_jvm=$(glue_pick "$SRC_A/jvm/arcadedb_jvm-26.11.1.post2-py3-none-manylinux_2_28_x86_64.whl" "$SRC_A_FALLBACK/arcadedb_jvm-26.11.1.post2-py3-none-manylinux_2_28_x86_64.whl")
SHA_A_native=f0ee610944707bdc51201ef5d7a0efb491265648ac7baf9d7bab5b480ac9d51e   # PyPI arcadedb 26.11.1.post2 (bindings 14548090045494d8ce1d1595aea813e84ee7fa67, engine a3a5d124572608412aa187f9c4b290e071699473)
SHA_A_jvm=20b5ecf30cb4f7a9f6c8809a6e109686b6b957d62799be254f7f20b4cf8614d1      # PyPI arcadedb-jvm 26.11.1.post2
TREE_SHA_A_native=70d2529fc3093ad6db067ed5b54317837634d66e28163c39de772b0c26327a50   # find . -type f (no .pyc) | sort | sha256sum | sha256sum, from merged-wheels-pair-post2/SOURCE.txt
TREE_SHA_A_jvm=2d373d7792782504f52404187f64967ea01db5aa4f7b03e1bd9b64ce0089c38d
PYV=3.12; NP=2.5.4; PA=26.0.0; PD=3.1.0; JP=1.7.1   # numpy, pyarrow, pandas, JPype1 (JVM arms only): the versions of the post1 glue study; dry.sh runs them with --offline, so a version missing from the uv cache fails there, not at night
# HEAP = what users get: JVM wheel default (MaxRAMPercentage=50, G1); native isolate the equal explicit flag, 50% of MemTotal (the wheel's default written out, Serial GC, no -Xms), so a night run and a run under quiet_build agree.
ISOLATE_ARGS=${GLUE_ISOLATE_ARGS:-"-Xmx$(awk '/MemTotal/{print int($2*0.5/1024)}' /proc/meminfo)m"}
HEAP_NOTE_J="bindings default -XX:MaxRAMPercentage=50 (no heap flag passed), G1"; HEAP_NOTE_N="explicit $ISOLATE_ARGS = the wheel's default -XX:MaximumHeapSizePercent=50 written out, Serial GC, no -Xms"
WORK=${GLUE_WORK:-$BASE/work}
PROG=$H_ENV/post3_ab.py
# units, all with the A/A control (arms ABZ): UNIT:ARMS. The roles of the figures are in score.py and README section 2.
UNITS="j_rd_plain:ABZ j_rd_tagged:ABZ j_ins_ts:ABZ j_ctl:ABZ n_tx:ABZ n_upd:ABZ n_vec:ABZ n_ctl:ABZ"

# ---- THE CANDIDATE (owner fills these six lines; nothing else in this file changes) ----
GLUE_B_NATIVE_WHL=$BUILD_SCRATCH/post3-ci-gate/native/arcadedb-26.11.1.post3-py3-none-manylinux_2_28_x86_64.whl      # absolute path of the CI-built native candidate wheel (arcadedb-*.whl, built by CI from a release-branch candidate commit, never an untagged moving main)
GLUE_B_NATIVE_SHA256=c0ac931747cde1ec58bbc50be27c5fb9b116da2129bd7849cf017c2a60a494f8   # sha256 of that file
GLUE_B_JVM_WHL=$BUILD_SCRATCH/post3-ci-gate/jvm/arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl         # absolute path of the CI-built JVM candidate wheel (arcadedb_jvm-*.whl)
GLUE_B_JVM_SHA256=739f414a0f3b75c628e751fe2858ee67f1c40b3f99f77be107cb3e301c059458      # sha256 of that file
GLUE_B_COMMIT=55b427a51d2e0b7a6c8c4a95c97c06ded38fb10d          # the bindings candidate commit (full SHA) both wheels were built from; recorded in OUT/arms.txt
GLUE_B_CI_RUNS="https://github.com/ArcadeData/arcadedb-python/actions/runs/43520464492 https://github.com/ArcadeData/arcadedb-python/actions/runs/43520459781"         # the two CI run URLs, space separated, native first; recorded in OUT/arms.txt
# ---- end of the candidate lines ----
GLUE_VARS="GLUE_B_NATIVE_WHL GLUE_B_NATIVE_SHA256 GLUE_B_JVM_WHL GLUE_B_JVM_SHA256 GLUE_B_COMMIT GLUE_B_CI_RUNS"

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
  for be in NATIVE JVM; do
    W=GLUE_B_${be}_WHL; S=GLUE_B_${be}_SHA256
    [ -f "${!W}" ] || { echo "$W: no such file ${!W}"; bad=1; continue; }
    [ "$(sha256sum "${!W}" | cut -d' ' -f1)" = "${!S}" ] || { echo "$W: sha256 of ${!W} is not $S (${!S})"; bad=1; continue; }
    A=SHA_A_$([ "$be" = NATIVE ] && echo native || echo jvm)
    [ "${!S}" != "${!A}" ] || { echo "$W is the released post2 file (same sha256), not a candidate"; bad=1; }
  done
  return $bad
}
glue_tree_sha() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }

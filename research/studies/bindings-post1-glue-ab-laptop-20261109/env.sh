# sourced by run_ab.sh, run_one.sh, prep.sh, release.sh, smoke.sh. REMOVE WHEN: the bindings-post1-glue-ab-laptop study (README.md here) is finished and its verdict is folded into the post1 release record.
# Arm A (and Z = A again) = the RELEASED 26.11.1 wheel of each backend, pinned by sha256; arm B = the CANDIDATE wheel of each backend, given by a path and a sha256 in four variables (environment, or candidate.env here).
# The candidate does not exist yet (2026-11-09): glue_candidate_check says which variable is missing, and run_ab.sh / release.sh refuse (exit 4) until all four are set and match.
H_ENV=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
BASE=${GLUE_BASE:-$HOME/build-scratch/bindings-post1-glue-ab-20261109}
SRC=${GLUE_SRC:-$HOME/build-scratch/merged-wheels-pair-release-26.11.1}   # the PyPI files of 26.11.1 (bindings 2f28a328be, engine a3a5d12457); sha256 below are checked at every prep
WHL_A_native=$SRC/native/arcadedb-26.11.1-py3-none-manylinux_2_28_x86_64.whl
SHA_A_native=3baccb356e5b48425c7d1c7d6f916b3a646a8429cf82ae595bcecdb9e30c8c54
WHL_A_jvm=$SRC/jvm/arcadedb_jvm-26.11.1-py3-none-manylinux_2_28_x86_64.whl
SHA_A_jvm=fb88664af2e9a52f0a8099e7b0e3d2bceb03437c1658f4c7fc825777b0db8934
TREE_SHA_A_native=501b5235b5f8d5e26a0715ba3cc54fda1fee7748fe2870b784329e02fba74be9   # find . -type f (no .pyc) | sort | sha256sum | sha256sum (the result-transport pin of the same wheel)
TREE_SHA_A_jvm=1f633fd7914aa46dd4f3c4922bb88c30bd804563c873fc60b0b5040554f6db74
PYV=3.12; NP=2.5.4; PA=26.0.0; PD=3.1.0; JP=1.7.1   # numpy, pyarrow, pandas, JPype1 (JVM arms only): all in the uv cache (every study of this laptop runs uv --offline)
# HEAP = what users get: JVM wheel default (MaxRAMPercentage=50, G1); native isolate the equal explicit flag, 50% of MemTotal (the wheel's default written out, Serial GC, no -Xms), so a night run and a run under quiet_build agree.
ISOLATE_ARGS=${GLUE_ISOLATE_ARGS:-"-Xmx$(awk '/MemTotal/{print int($2*0.5/1024)}' /proc/meminfo)m"}
HEAP_NOTE_J="bindings default -XX:MaxRAMPercentage=50 (no heap flag passed), G1"; HEAP_NOTE_N="explicit $ISOLATE_ARGS = the wheel's default -XX:MaximumHeapSizePercent=50 written out, Serial GC, no -Xms"
WORK=${GLUE_WORK:-$BASE/work}
PROG=$H_ENV/glue_ab.py
# unit table: UNIT:ARMS:ROLE (ARMS = ABZ with the A/A control, AB without), per backend; INFO units run fewer rounds (README section 4)
UNITS_GATING="n_li_par:ABZ n_li_date:ABZ n_rowops:ABZ j_li_par:ABZ"
UNITS_CONTROL="n_li_seq:AB n_vtx_cv:AB j_li_num:AB j_vtx_cv:AB"
UNITS_CONFOUNDED="n_vtx_df:AB j_vtx_df:AB"
UNITS_INFO="j_li_impar:AB n_read:AB j_read:AB"
GLUE_VARS="GLUE_B_NATIVE_WHL GLUE_B_NATIVE_SHA256 GLUE_B_JVM_WHL GLUE_B_JVM_SHA256"

glue_load_candidate() { # read candidate.env (NAME=value lines) for variables that the environment does not already set
  local f=$H_ENV/candidate.env k v
  [ -f "$f" ] || return 0
  while IFS='=' read -r k v || [ -n "$k" ]; do
    case $k in
      GLUE_B_NATIVE_WHL|GLUE_B_NATIVE_SHA256|GLUE_B_JVM_WHL|GLUE_B_JVM_SHA256) [ -n "${!k:-}" ] || export "$k=$v";;
    esac
  done < "$f"
}
glue_candidate_check() { # prints one problem per line, returns 1 when there is any: a variable unset or empty, a wheel file missing, a sha256 that does not match
  local k bad=0 be W S
  for k in $GLUE_VARS; do [ -n "${!k:-}" ] || { echo "missing variable $k (environment or candidate.env)"; bad=1; }; done
  for be in NATIVE JVM; do
    W=GLUE_B_${be}_WHL; S=GLUE_B_${be}_SHA256
    [ -n "${!W:-}" ] && [ -n "${!S:-}" ] || continue
    [ -f "${!W}" ] || { echo "$W: no such file ${!W}"; bad=1; continue; }
    [ "$(sha256sum "${!W}" | cut -d' ' -f1)" = "${!S}" ] || { echo "$W: sha256 of ${!W} is not $S (${!S})"; bad=1; }
    case $(basename "${!W}") in *-26.11.1-py3-*) echo "$W: ${!W} is the released 26.11.1 wheel, not a candidate"; bad=1;; esac
  done
  return $bad
}
glue_tree_sha() { ( cd "$1" && find . -type f -not -name '*.pyc' -not -path '*/__pycache__/*' | sort | xargs -d '\n' sha256sum | sha256sum | cut -d' ' -f1 ); }

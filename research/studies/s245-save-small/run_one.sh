#!/usr/bin/env bash
# run_one.sh ARM: one timed run of the study's cell with the wheel of ARM (A, B or Z; Z is A again). The last stdout line is the JSON
# `study.py` prints. Refuses an unpinned or changed wheel and a changed kit.
set -euo pipefail
H="$(cd "$(dirname "$0")" && pwd)"
ARM="${1:?usage: run_one.sh ARM}"
. "$H/env.sh"
(cd "$H" && sha256sum --quiet -c SHA256SUMS) || { echo "run_one.sh: the kit differs from SHA256SUMS" >&2; exit 2; }
case "$ARM" in A | Z) K=A ;; B) K=B ;; *) echo "run_one.sh: arm must be A, B or Z" >&2; exit 2 ;; esac
w="${K}_WHEEL"; s="${K}_SHA"
WHL="${!w}"; SHA="${!s}"
case "$WHL$SHA" in *FILL_ME*) echo "run_one.sh: arm $ARM is not pinned yet (FILL_ME in env.sh): the candidate wheel is missing" >&2; exit 4 ;; esac
F="${WHEEL_DIR:-$H/wheels}/$K/$WHL"   # the two arms hold the same file name, in wheels/A and wheels/B (make_wheels.py)
[ -f "$F" ] || { echo "run_one.sh: $F is missing (fetch_wheels.sh, or copy it as README.md says)" >&2; exit 4; }
[ "$(sha256sum "$F" | cut -d' ' -f1)" = "$SHA" ] || { echo "run_one.sh: $F has another sha256 than env.sh" >&2; exit 4; }
export STUDY_ARM="$ARM" STUDY_WORK="${STUDY_WORK:-$H/work}"
exec uv run --no-project --python "$PYV" --with "numpy==$NUMPY" --with "pyarrow==$PYARROW" --with "$F" \
    python -I "$H/study.py" "$CELL"

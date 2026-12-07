#!/usr/bin/env bash
# REMOVE WHEN: the bindings A/B study (README.md here) is finished.
# py.sh PROG.py args...: run a program of this folder with the wheel (WHEEL=/path/arcadedb_embedded-*.whl) or, for untimed smoke runs before the PRs
# are merged, with OVERLAY=<dir from setup_overlay.sh> on PYTHONPATH (then jpype1 comes from PyPI). BENCH_HEAP etc: see bcommon.py.
# 2026-10-23: the interpreter is STUDY_PY (default 3.12, the same for every arm and engine) and the wheel's tag MUST match it: a cp314 wheel under `--python 3.12` made
# uv fail at once and qMA05 timed 135 empty pairs on mini (see README, "2026-10-23 incident"). A mismatch now exits 3 with the reason on stderr; run_ab.sh turns that into an abort.
PYV=${STUDY_PY:-3.12}
H=$(cd "$(dirname "$0")" && pwd)
W=(--with pandas --with polars --with pyarrow --with psutil --with numpy)
if [ -n "${OVERLAY:-}" ]; then export PYTHONPATH=$OVERLAY; W+=(--with jpype1)
else : "${WHEEL:?set WHEEL=/path/to/arcadedb_embedded wheel (or OVERLAY=... for an untimed smoke)}"; W+=(--with "$WHEEL")
  [ -f "$WHEEL" ] || { echo "py.sh REFUSED: WHEEL $WHEEL does not exist" >&2; exit 3; }
  tag=$(basename "$WHEEL" | sed -n 's/.*-cp\([0-9]\)\([0-9]*\)-cp[0-9]*-.*/\1.\2/p')
  [ -z "$tag" ] || [ "$tag" = "$PYV" ] || { echo "py.sh REFUSED: $(basename "$WHEEL") is a cp${tag/./} wheel but the study runs Python $PYV (set STUDY_PY=$tag only for a whole separate study, never mixed with other arms)" >&2; exit 3; }
fi
[ -z "${PY_CHECK_ONLY:-}" ] || exit 0   # run_ab.sh asks once before its first run: only the checks above
cd "$H" && exec uv run --no-project --python "$PYV" "${W[@]}" python "$@"

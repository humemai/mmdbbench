#!/usr/bin/env bash
# A claim of the new lane pilot of humemai/mmdbbench#164. The Humem Worker starts it as `bash ./run_ab.sh` with OUT=<label> and HUMEM_HOST_LANE, HUMEM_HOST_CPUS,
# HUMEM_HOST_CELL_CLASS in the environment; it pins the unit to the lane's cores. pilot_run.py finds the claim by OUT in order*.json and runs the units of its stage.
# It writes ./$OUT/rows.jsonl, ./$OUT/logs/ and, at the end, ./$OUT/analysis.txt. The analysis is judge.py's, over the whole folder.
# Exit: 0 done (a failed unit is a row, not an exit code), 2 usage, a refused claim or files that differ from SHA256SUMS, 4 a pin or a rendezvous failed, 5 wrong cores.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PATH="$HOME/.local/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
: "${OUT:?OUT is not set}"
case "$OUT" in "" | . | .. | */*) echo "OUT must be a plain label" >&2; exit 2 ;; esac
(cd "$HERE" && sha256sum --quiet -c SHA256SUMS) || { echo "the study folder differs from SHA256SUMS: a partial copy or an edit; rebuild the folder, never edit it" >&2; exit 2; }
set -a
# shellcheck source=/dev/null
. "$HERE/config.env"
set +a
PY=(python3)
if ! python3 -c 'import sys; sys.path.insert(0, "repo/experiments"); import make_2611_stages' >/dev/null 2>&1; then
    PY=(uv run --no-project python)
fi
"${PY[@]}" "$HERE/pilot_run.py"

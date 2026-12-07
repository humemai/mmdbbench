#!/usr/bin/env bash
# The launcher of the lane layout study of this folder (PREREG.md has the question, the layouts, and the rules; config.json this host's values).
# The Humem Worker starts it in the study folder as `bash ./run_ab.sh` with OUT=<label>; its output goes to night.log. Labels:
#   smoke          every distinct run once, short. A setup check that prints no figure.
#   main           the first set of layouts of config.json. main-b: the second set (hosts that have one). main-r2, main-b-r2: the one unchanged rerun.
# Everything is written below ./$OUT; a restarted job keeps the finished runs; analysis.txt is written last.
# Exit: 0 all planned runs are in (smoke: passed), 2 usage or the kit differs from its sums, 4 runs failed, 5 refused (not the solo lane, not the
# registered host, or not quiet), 7 the deadline stopped it before the planned rounds (declared in END_CODES; analysis.txt is of what exists).
# KIT_DRYRUN=1 runs the orchestration and the report with made-up runs and no host checks: it tests the kit and measures nothing (KIT_OUT_ROOT: where).
# KIT_BY_HAND=1: started by a person's own command and not by the Worker (see PREREG.md); the lane check is then skipped.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
OUT="${OUT:-}"
if ! [[ "$OUT" =~ ^(smoke|main|main-b)(-r2)?$ ]] || [ "$OUT" = smoke-r2 ]; then
    echo "OUT must be smoke, main, main-b, main-r2, or main-b-r2 (got '$OUT')" >&2
    exit 2
fi
(cd "$HERE" && sha256sum --quiet -c SHA256SUMS) || {
    echo "the kit differs from SHA256SUMS: a partial copy or an edit" >&2
    exit 2
}
DRY="${KIT_DRYRUN:-0}"
O="$HERE/$OUT"
if [ "$DRY" = 1 ]; then
    O="${KIT_OUT_ROOT:?a dry run needs KIT_OUT_ROOT}/$OUT"
elif [ "${KIT_BY_HAND:-0}" != 1 ] && [ "${HUMEM_HOST_LANE:-}" != solo ]; then
    mkdir -p "$O"
    echo "refused: HUMEM_HOST_LANE is '${HUMEM_HOST_LANE:-}', and this study runs alone on the host (the solo lane)" | tee "$O/REFUSED.txt" >&2
    exit 5
fi
mkdir -p "$O"
rm -f "$O/analysis.txt" "$O/REFUSED.txt"
export PATH="$HOME/.local/bin:$PATH"
py=(uv run --no-project --offline python -I -B)
# No exec: this shell stays the unit's main process on the lane's cores (the Worker reads its core list after the start), while the study pins its own
# processes. A host with owner cores has confine.sh: it keeps the owner's desktop on those cores for the whole study (the laptop's kit only).
if [ -f "$HERE/confine.sh" ] && [ "$DRY" != 1 ]; then
    bash "$HERE/confine.sh" "${py[@]}" "$HERE/study.py" "$OUT" "$O"
else
    "${py[@]}" "$HERE/study.py" "$OUT" "$O"
fi

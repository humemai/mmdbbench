#!/usr/bin/env bash
# The Worker starts this in the study folder as `bash ./run_ab.sh` with OUT=<label>; output goes to night.log.
# Labels: smoke (tiny, one round, a setup check and never a result), main, main-r2 (the one unchanged rerun PREREG.md
# allows). Rules: PREREG.md, written before any timed run. The result is $OUT/analysis.txt.
# Queued on the laptop's first compare lane with no cell class, so the Worker keeps compare2 waiting (humem-ops #604).
# Exit: 0 done, 2 usage or a sum or a pin is wrong, 4 a unit or the score failed, 5 not confined, 6 not alone.
# DRYRUN=1 skips the lane confinement, the lane refusal and the timed lock (OUT_ROOT holds the output); it measures nothing.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PATH="$HOME/.local/bin:$PATH" PYTHONDONTWRITEBYTECODE=1
set -a
# shellcheck source=/dev/null
. "$HERE/config.env"
set +a
OUT="${OUT:-}"
case "$OUT" in
smoke | main | main-r2) ;;
*) echo "OUT must be smoke, main or main-r2 (got '$OUT')" >&2; exit 2 ;;
esac
DRY="${DRYRUN:-0}"
O="$HERE/$OUT"
[ "$DRY" != 1 ] || O="${OUT_ROOT:?a dry run needs OUT_ROOT}/$OUT"
# shellcheck source=guard.sh
. "$HERE/guard.sh"
py=(uv run --no-project --python 3.12 python -I -B)
rc=0
"${py[@]}" "$HERE/study.py" "$OUT" "$O" 2>&1 | tee -a "$O/log.txt" || rc=${PIPESTATUS[0]}
[ "$rc" = 0 ] || rc=4
if [ "$rc" = 0 ]; then
    "${py[@]}" "$HERE/score.py" "$OUT" "$O" >"$O/analysis.txt.new" && mv "$O/analysis.txt.new" "$O/analysis.txt" || rc=4
fi
throttle end >>"$O/env.txt"
lanes_check end >"$O/lanes-end.txt" 2>&1 || true
printf 'finished %s rc %s\n' "$(date -Is)" "$rc" >>"$O/env.txt"
exit "$rc"

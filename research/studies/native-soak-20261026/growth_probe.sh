#!/usr/bin/env bash
# growth_probe.sh SECS TAG: variant A of soak.py for SECS (default 1200) with the database KEPT, and a per-file size listing every 300 s
# and at the end, to attribute the disk growth of run-clean (2026-10-29: a sliding-window workload grew to 1.3 GB and 51 files in 3 h,
# INFO-only in the pass rule; round time rose about 4x with it). Sizes only, no timing claim: a MEASURE 0 line. Same wheel and env as the soak.
# Output: TAG/A/{meta.json,samples.jsonl,...}, TAG/files.txt ("# t=Ns" blocks of "bytes name"); database left in $S/db-TAG-A for a look.
set -u
HERE=$(cd "$(dirname "$0")" && pwd); SECS=${1:-1200}; TAG=${2:-growth}
S=$BUILD_SCRATCH/native-soak-20261026; export UV_PROJECT_ENVIRONMENT=$S/venv
W=$(ls "$S"/wheel/*.whl | head -1); HEAD=$(cat "$HERE/WHEEL_HEAD"); OUT=$HERE/$TAG; DB=$S/db-$TAG-A; LOG=$S/logs/$TAG-A.log
mkdir -p "$OUT/A" "$S/logs"; : > "$OUT/files.txt"
snap() { { echo "# $1"; find "$DB" -maxdepth 1 -type f -printf '%s %f\n' | sort -k2; } >> "$OUT/files.txt"; }
uv run --frozen --project "$HERE" python -I "$HERE/soak.py" --variant A --seconds "$SECS" --sample-s 60 \
  --outdir "$OUT/A" --db-path "$DB" --wheel "$W" --head "$HEAD" --log "$LOG" > "$LOG" 2>&1 & p=$!
t=0; while kill -0 "$p" 2>/dev/null; do sleep 30; t=$((t + 30)); [ $((t % 300)) = 0 ] && [ -d "$DB" ] && snap "t=${t}s"; done
wait "$p"; rc=$?; snap "final rc=$rc"
grep -q '^[0-9]' "$OUT/files.txt" || { echo "growth_probe: no file listing"; exit 1; }
exit $rc

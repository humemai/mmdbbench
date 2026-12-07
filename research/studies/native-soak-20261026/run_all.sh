#!/usr/bin/env bash
# run_all.sh TAG: variant A then variant B, SOAK_SECONDS each (default 10800 = 3 h), one after the other on the same two cores.
# 2026-10-26: run it as MEASURE=1 bash tools/quiet_build.sh ./run_all.sh TAG (alone on the laptop; CORES.md scheduling rule); SOAK_CPUS (default 8,9) off the user's P-cores 0-3.
# Before 2026-10-26 NOT through quiet_build.sh: it sets the laptop-quiet flag for the whole job and would stop the timed A/B queue for 6 hours
# (read its header 2026-10-26). Memory is accounted by a systemd user scope instead (MemoryMax=4G, no swap); cores 0,1 only (never 6,7); nice 19.
# Files: <TAG>/<V>/{meta.json,samples.jsonl,errors.jsonl,checkpoint.json,DONE}, <TAG>/ALL_DONE at the end; engine log in ~/build-scratch/native-soak-20261026/logs.
# Never edit this file while it runs (bash reads scripts by offset).
set -u
HERE=$(cd "$(dirname "$0")" && pwd); TAG=${1:?usage: run_all.sh TAG}; SECS=${SOAK_SECONDS:-10800}; SAMPLE=${SOAK_SAMPLE_S:-60}
S=$BUILD_SCRATCH/native-soak-20261026; export UV_PROJECT_ENVIRONMENT=$S/venv
W=$(ls "$S"/wheel/*.whl | head -1); HEAD=$(cat "$HERE/WHEEL_HEAD"); mkdir -p "$S/logs" "$HERE/$TAG"; rm -f "$HERE/$TAG/ALL_DONE"
for V in A B; do
  OUT=$HERE/$TAG/$V; LOG=$S/logs/$TAG-$V.log; mkdir -p "$OUT"
  echo "$(date -u +%FT%TZ) start $V" >> "$HERE/$TAG/markers.log"
  systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 -- taskset -c "${SOAK_CPUS:-8,9}" nice -n 19 \
    uv run --frozen --project "$HERE" python -I "$HERE/soak.py" --variant "$V" --seconds "$SECS" --sample-s "$SAMPLE" \
    --outdir "$OUT" --db-path "$S/db-$TAG-$V" --wheel "$W" --head "$HEAD" --log "$LOG" > "$LOG" 2>&1
  echo "$(date -u +%FT%TZ) end $V exit=$?" >> "$HERE/$TAG/markers.log"
  rm -rf "$S/db-$TAG-$V"; gzip -f "$LOG"
done
cat "$HERE/$TAG/A/DONE" "$HERE/$TAG/B/DONE" > "$HERE/$TAG/ALL_DONE" 2>/dev/null || echo "missing DONE file" > "$HERE/$TAG/ALL_DONE"

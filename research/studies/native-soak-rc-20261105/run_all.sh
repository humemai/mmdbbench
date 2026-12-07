#!/usr/bin/env bash
# run_all.sh TAG: variant A then variant B, SOAK_SECONDS each (default 10800 = 3 h), one after the other on the same two cores.
# RC re-run (2026-11-05, copy of ../native-soak-20261026/run_all.sh): the wheel is an INPUT, SOAK_RC_DIR=~/build-scratch/soak-rc-<sha10>
# (written by 01-fetch.sh: wheel/*.whl, IDENTITY.json, WHEEL_HEAD, WHEEL_SHA256, IDENTITY.ok). The run refuses to start unless IDENTITY.ok exists,
# the wheel's sha256 equals the recorded one, and the identity names the engine RC_ENGINE (default 26.11.1) and the commit in WHEEL_HEAD.
# Run it as MEASURE=1 through quiet_build (MEASURE-QUEUE line soak-rc; alone on the laptop, CORES.md); SOAK_CPUS default 8,9, off the user's
# cores 0-3 and the timed pair 6,7. It takes no timed lock. Memory by a systemd user scope (MemoryMax=4G, no swap); nice 19.
# Files: <TAG>/<V>/{meta.json,samples.jsonl,errors.jsonl,checkpoint.json,DONE}, <TAG>/identity.json (copy), <TAG>/ALL_DONE at the end.
# Never edit this file while it runs (bash reads scripts by offset).
set -u
HERE=$(cd "$(dirname "$0")" && pwd); TAG=${1:?usage: SOAK_RC_DIR=... run_all.sh TAG}; SECS=${SOAK_SECONDS:-10800}; SAMPLE=${SOAK_SAMPLE_S:-60}
RC=${SOAK_RC_DIR:?SOAK_RC_DIR must name ~/build-scratch/soak-rc-<sha10>}; ENG=${RC_ENGINE:-26.11.1}
[ -e "$RC/IDENTITY.ok" ] || { echo "run_all: $RC/IDENTITY.ok is missing (run 01-fetch.sh first)" >&2; exit 2; }
W=$(ls "$RC"/wheel/*.whl 2>/dev/null | head -1); [ -n "$W" ] || { echo "run_all: no wheel in $RC/wheel" >&2; exit 2; }
HEAD=$(cat "$RC/WHEEL_HEAD"); want=$(awk '{print $1}' "$RC/WHEEL_SHA256"); have=$(sha256sum "$W" | awk '{print $1}')
[ "$want" = "$have" ] || { echo "run_all: wheel sha256 $have != recorded $want" >&2; exit 2; }
uv run --no-project python -I -c '
import json, sys
i = json.load(open(sys.argv[1] + "/IDENTITY.json")); eng, head, sha = sys.argv[2], sys.argv[3], sys.argv[4]
bad = [k for k, v in (("engine_version", eng), ("source_commit", head), ("commit", head), ("sha256", sha)) if i.get(k) != v]
sys.exit("run_all: IDENTITY.json differs from the expected " + ", ".join(bad) if bad else 0)' "$RC" "$ENG" "$HEAD" "$have" || exit 2
export UV_PROJECT_ENVIRONMENT=$RC/venv
mkdir -p "$RC/logs" "$HERE/$TAG"; rm -f "$HERE/$TAG/ALL_DONE"; cp "$RC/IDENTITY.json" "$HERE/$TAG/identity.json"
for V in A B; do
  OUT=$HERE/$TAG/$V; LOG=$RC/logs/$TAG-$V.log; mkdir -p "$OUT"
  echo "$(date -u +%FT%TZ) start $V wheel=$have commit=$HEAD engine=$ENG" >> "$HERE/$TAG/markers.log"
  systemd-run --user --scope -q -p MemoryMax=4G -p MemorySwapMax=0 -- taskset -c "${SOAK_CPUS:-8,9}" nice -n 19 \
    uv run --frozen --project "$HERE" --with "$W" python -I "$HERE/soak.py" --variant "$V" --seconds "$SECS" --sample-s "$SAMPLE" \
    --outdir "$OUT" --db-path "$RC/db-$TAG-$V" --wheel "$W" --head "$HEAD" --log "$LOG" > "$LOG" 2>&1
  echo "$(date -u +%FT%TZ) end $V exit=$?" >> "$HERE/$TAG/markers.log"
  rm -rf "$RC/db-$TAG-$V"; gzip -f "$LOG"
done
cat "$HERE/$TAG/A/DONE" "$HERE/$TAG/B/DONE" > "$HERE/$TAG/ALL_DONE" 2>/dev/null || echo "missing DONE file" > "$HERE/$TAG/ALL_DONE"
# The wheel must still be the recorded one at the end; a changed file voids the run.
[ "$(sha256sum "$W" | awk '{print $1}')" = "$want" ] || echo "$(date -u +%FT%TZ) WHEEL CHANGED DURING THE RUN" >> "$HERE/$TAG/markers.log"

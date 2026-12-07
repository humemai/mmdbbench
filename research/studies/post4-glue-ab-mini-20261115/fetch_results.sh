#!/usr/bin/env bash
# fetch_results.sh PR... (2026-11-15). On the LAPTOP: copies the small result files of the mini's per-candidate runs (ab-score.md, ab.txt, weak.txt, units.txt, arms.txt, wheel.txt, score.out, probe/, mini/ with the start and end read-backs, the gate
# log, the watcher series and the noise slice; NOT the per-run ab/ raw files unless FETCH_RAW=1) from ~/studies/post4-glue-ab-20261115/repros/post4-glue-ab-laptop-20261114/cand-<PR> on the mini into this kit folder cand-<PR>/, read only on the mini.
set -euo pipefail
export SSH_AUTH_SOCK=${SSH_AUTH_SOCK:-/run/user/1000/gcr/.ssh}
K=$(cd "$(dirname "$0")" && pwd); M=${MINI_HOST:-mini}; SRC=studies/post4-glue-ab-20261115/repros/post4-glue-ab-laptop-20261114
for pr in "$@"; do
  mkdir -p "$K/cand-$pr"
  EX=(--exclude 'ab/')
  [ -z "${FETCH_RAW:-}" ] || EX=()
  rsync -a --partial ${EX[@]+"${EX[@]}"} "$M:$SRC/cand-$pr/" "$K/cand-$pr/"
  echo "cand-$pr: $(ls "$K/cand-$pr" | tr '\n' ' ')"
done

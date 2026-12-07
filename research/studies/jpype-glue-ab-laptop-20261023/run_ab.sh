#!/usr/bin/env bash
# REMOVE WHEN: the JPype glue A/B (../jpype-glue-ab-20261022/README.md) is finished and its figures are in the guide.
# Laptop night-queue wrapper of ../jpype-glue-ab-20261022 (thin: its run_ab.sh / py.sh / probe.py run unchanged; run_ab.sh gained env-gated night hooks and the empty-run guard). 2026-10-23.
# A = main bindings, B = branch jpype-glue-crossings on ONE base wheel each (cp314 pair ~/build-scratch/jpype-glue-arms, SHA256SUMS; py.sh default PY=3.14). ABBA, 12 rounds then +2 to 10 clean pairs, cap 20.
# Every ROUND holds the shared timed lock (night_take/night_release), night_gate before every run, cores 6,7; NIGHT_DEADLINE rolling: exit 75 = paused (resume skips finished runs), 4 = EMPTY_MAX (3) runs in a row without a RESULT line, 1 = wheel hash changed.
# Env: OUT (default ./ab), ROUNDS, MAXROUND, CPUS (default 6,7), NIGHT_DRY=1, NIGHT_LOCK (dry runs); probe args after the script name (dry runs: --rows 20000 --vtx 10000 --cols 20000 --idx 5000 --queries 50 --rids 1000).
set -u
H=$(cd "$(dirname "$0")" && pwd); S=$H/../jpype-glue-ab-20261022; export NIGHT_LIB=$H/../laptop-night-queue-20261022/night_lib.sh; . "$NIGHT_LIB"
O=${OUT:-$H/ab}; case $O in /*) ;; *) O=$H/$O;; esac; mkdir -p "$O"
if [ -n "${NIGHT_DEADLINE:-}" ]; then echo "$NIGHT_DEADLINE" > "$O/deadline"; else [ -s "$O/deadline" ] || date -d "tomorrow 01:30" +%s > "$O/deadline"; fi
export NIGHT_DEADLINE=$(cat "$O/deadline")
( cd "$H" && sha256sum -c --quiet SHA256SUMS ) || { echo "pinned wheels changed: stop"; exit 1; }
export WHEEL_MAIN=$(awk '/\/main\//{print $2}' "$H/SHA256SUMS") WHEEL_BRANCH=$(awk '/\/branch\//{print $2}' "$H/SHA256SUMS") OUT=$O CPUS=${CPUS:-6,7}
cd "$S" && exec bash ./run_ab.sh "$@"

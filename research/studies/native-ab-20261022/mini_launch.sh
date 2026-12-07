#!/usr/bin/env bash
# REMOVE WHEN: the native-ab study is finished. Run on the laptop: mini_launch.sh [--start]. Copies this folder's code and the pinned artifacts to ~/ab-2610/repros/native-ab-20261022 on mini with
# `nice -n 19 ionice -c3 rsync --bwlimit=5000` (the only allowed way to put files on mini while a stage runs; the remote rsync is niced and pinned to helper cores 16-19 too), writes mini_SHA256SUMS here (laptop side),
# verifies it on mini (sha256sum -c, nice, cores 16-19) and syntax-checks the scripts there. With --start it also starts the WAITING driver detached on mini (setsid nohup; a sleep loop until the calibration's DONE) and prints its PID.
set -eu
D=$(cd "$(dirname "$0")" && pwd); STUDY=$(basename "$D"); R=ab-2610/repros/$STUDY; O=ab-2610/out/$STUDY; MAN=$D/mini_SHA256SUMS
DIRS=( "$HOME/build-scratch/native-ab/20261022-p7|pin" )   # 2026-10-22: phase-7 re-pin (the laptop dir 20261022 = phase 6 is kept)                                                                   # SRC_DIR|DEST (copied as a whole)
FILES=( "$HOME/build-scratch/wheel-26.10.2-keep/arcadedb_embedded-26.10.2-cp312-cp312-manylinux_2_34_x86_64.whl|wheels" )   # SRC_FILE|DEST_DIR
RS() { nice -n 19 ionice -c3 rsync --bwlimit=5000 --rsync-path='nice -n 19 ionice -c3 taskset -c 16-19 rsync' "$@"; }
ssh mini "mkdir -p ~/$R ~/$O"
CODE=$(cd "$D" && ls -1 | grep -E '^(lane_.*|mini_[a-z_]+\.sh|probe\.py|to_jsonl\.py|train_.*\.py|README\.md)$')
( cd "$D" && RS -a $CODE "mini:$R/" ); ( cd "$D" && sha256sum $CODE ) > "$MAN"
for p in "${DIRS[@]}"; do s=${p%%|*}; t=${p##*|}; RS -a "$s/" "mini:$R/$t/"; ( cd "$s" && find . -type f -print0 | sort -z | xargs -0 sha256sum ) | sed "s# \./# $t/#" >> "$MAN"; done
for p in "${FILES[@]}"; do s=${p%%|*}; t=${p##*|}; RS -a --mkpath "$s" "mini:$R/$t/"; echo "$(sha256sum "$s" | cut -d' ' -f1)  $t/$(basename "$s")" >> "$MAN"; done
RS -a "$MAN" "mini:$R/"
ssh mini bash -s <<REMOTE
cd ~/$R && nice -n 19 ionice -c3 taskset -c 16-19 sha256sum -c mini_SHA256SUMS > /tmp/.lane-sha.\$\$ 2>&1; rc=\$?
echo "mini sha256: \$(grep -c ': OK\$' /tmp/.lane-sha.\$\$) ok of \$(wc -l < mini_SHA256SUMS) (rc=\$rc)"; grep -v ': OK\$' /tmp/.lane-sha.\$\$; rm -f /tmp/.lane-sha.\$\$
for f in lane_lib.sh mini_*.sh; do bash -n \$f || echo "SYNTAX \$f"; done; python3 -I -c 'import ast; ast.parse(open("lane_check.py").read())' && echo "syntax ok"
REMOTE
[ "${1:-}" = --start ] || { echo "copied and verified; not started (use --start)"; exit 0; }
ssh mini bash -s <<REMOTE
set -u; cd ~/$R
{ [ -e ~/$O/DONE ] || [ -e ~/$O/NOSTART ]; } && { echo "REFUSED: a marker exists in ~/$O"; exit 2; }
for p in \$(pgrep -f '[m]ini_driver.sh'); do tr '\0' ' ' < /proc/\$p/cmdline | grep -q "$STUDY" && { echo "REFUSED: a driver runs as PID \$p"; exit 2; }; done
setsid nohup bash ~/$R/mini_driver.sh >> ~/$R/driver.out 2>&1 < /dev/null &
sleep 3; echo "driver PID \$(cat ~/$O/driver.pid)"
REMOTE

#!/usr/bin/env bash
# REMOVE WHEN: the savepoint-ab study is finished. Run on the laptop AFTER pin.sh: mini_launch.sh [--start]. Copies this folder's code and ./pin to ~/ab-2610/repros/savepoint-ab-20261022 on mini with `nice -n 19 ionice -c3 rsync --bwlimit=5000` (remote rsync niced, cores 16-19; the only allowed way
# to put files on mini while a stage runs), writes mini_SHA256SUMS (laptop side), verifies it on mini and syntax-checks the scripts there. With --start it also starts the WAITING driver detached on mini (setsid nohup; a sleep loop until the calibration's DONE) and prints its PID. NOT RUN by the author of this folder.
set -eu
D=$(cd "$(dirname "$0")" && pwd); STUDY=$(basename "$D"); R=ab-2610/repros/$STUDY; O=ab-2610/out/$STUDY; MAN=$D/mini_SHA256SUMS
[ -s "$D/pin/SHA256SUMS" ] || { echo "no pin/: run pin.sh first (JAR=... PR_SHA=... ./pin.sh)"; exit 1; }; grep -q 'contains StatementSavepoint.class: True' "$D/pin/PIN.txt" || { echo "pin/ engine has no StatementSavepoint: refusing"; exit 1; }
RS() { nice -n 19 ionice -c3 rsync --bwlimit=5000 --rsync-path='nice -n 19 ionice -c3 taskset -c 16-19 rsync' "$@"; }
ssh mini "mkdir -p ~/$R ~/$O"
CODE=$(cd "$D" && ls -1 | grep -E '^(lane_.*|mini_[a-z_]+\.sh|env\.sh|prep\.sh|probe\.py|to_jsonl\.py|README\.md)$')
( cd "$D" && RS -a $CODE "mini:$R/" ); ( cd "$D" && sha256sum $CODE ) > "$MAN"
RS -a "$D/pin/" "mini:$R/pin/"; ( cd "$D/pin" && find . -type f -print0 | sort -z | xargs -0 sha256sum ) | sed "s# \./# pin/#" >> "$MAN"
RS -a "$MAN" "mini:$R/"
ssh mini bash -s <<REMOTE
cd ~/$R && nice -n 19 ionice -c3 taskset -c 16-19 sha256sum -c mini_SHA256SUMS > /tmp/.lane-sha.\$\$ 2>&1; rc=\$?
echo "mini sha256: \$(grep -c ': OK\$' /tmp/.lane-sha.\$\$) ok of \$(wc -l < mini_SHA256SUMS) (rc=\$rc)"; grep -v ': OK\$' /tmp/.lane-sha.\$\$; rm -f /tmp/.lane-sha.\$\$
for f in lane_lib.sh mini_*.sh env.sh prep.sh; do bash -n \$f || echo "SYNTAX \$f"; done; python3 -I -c 'import ast; ast.parse(open("lane_check.py").read()); ast.parse(open("probe.py").read())' && echo "syntax ok"
REMOTE
[ "${1:-}" = --start ] || { echo "copied and verified; not started (use --start)"; exit 0; }
ssh mini bash -s <<REMOTE
set -u; cd ~/$R
{ [ -e ~/$O/DONE ] || [ -e ~/$O/NOSTART ]; } && { echo "REFUSED: a marker exists in ~/$O"; exit 2; }
for p in \$(pgrep -f '[m]ini_driver.sh'); do tr '\0' ' ' < /proc/\$p/cmdline | grep -q "$STUDY" && { echo "REFUSED: a driver runs as PID \$p"; exit 2; }; done
setsid nohup bash ~/$R/mini_driver.sh >> ~/$R/driver.out 2>&1 < /dev/null &
sleep 3; echo "driver PID \$(cat ~/$O/driver.pid)"
REMOTE

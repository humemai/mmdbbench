#!/usr/bin/env bash
# REMOVE WHEN: the mini lane study of this folder is finished. UNTESTED, never run by its author (it touches mini). Run on the laptop by the parent when the slot is decided: mini_launch.sh. Copies this folder's code to ~/ab-2610/repros/<study> on mini with
# `nice -n 19 ionice -c3 rsync --bwlimit=5000` (remote side niced and pinned to helper cores 16-19), writes mini_SHA256SUMS, verifies it on mini and syntax-checks the scripts there. It does NOT start the driver and does NOT enqueue it (the README has the jobs.conf row and the lane_queue.sh line)
# and it does NOT pull images (README step 2). Same copy mechanism as ../native-ab-20261022/mini_launch.sh.
set -eu
D=$(cd "$(dirname "$0")" && pwd); STUDY=$(basename "$D"); R=ab-2610/repros/$STUDY; O=ab-2610/out/$STUDY; MAN=$D/mini_SHA256SUMS
RS() { nice -n 19 ionice -c3 rsync --bwlimit=5000 --rsync-path='nice -n 19 ionice -c3 taskset -c 16-19 rsync' "$@"; }
CODE=$(cd "$D" && ls -1 | grep -E '^(lane_lib\.sh|lane_check\.py|mini_(env|driver|run_one)\.sh|version\.conf|srvrun\.py|to_jsonl\.py|score\.py|insub_T\.json\.gz|probe\.sh|README\.md)$')
ssh mini "mkdir -p ~/$R ~/$O"; ( cd "$D" && RS -a $CODE "mini:$R/" ); ( cd "$D" && sha256sum $CODE ) > "$MAN"; RS -a "$MAN" "mini:$R/"
ssh mini bash -s <<REMOTE
cd ~/$R && nice -n 19 ionice -c3 taskset -c 16-19 sha256sum -c mini_SHA256SUMS > /tmp/.srvab-sha.\$\$ 2>&1; rc=\$?
echo "mini sha256: \$(grep -c ': OK\$' /tmp/.srvab-sha.\$\$) ok of \$(wc -l < mini_SHA256SUMS) (rc=\$rc)"; grep -v ': OK\$' /tmp/.srvab-sha.\$\$; rm -f /tmp/.srvab-sha.\$\$
for f in lane_lib.sh mini_*.sh version.conf; do bash -n \$f || echo "SYNTAX \$f"; done; for f in lane_check.py srvrun.py to_jsonl.py score.py; do python3 -I -c "import ast,sys; ast.parse(open(sys.argv[1]).read())" \$f || echo "SYNTAX \$f"; done; echo "syntax checked"
REMOTE
echo "copied and verified; not started, not enqueued"

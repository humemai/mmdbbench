#!/usr/bin/env bash
# cand_remote.sh: the LAPTOP side of the kit. REMOVE WHEN: post4 is released. PREPARED 2026-11-14, NEVER RUN. Touches the mini only under ~/cand-builds/kit (a few KB, niced) and through cand.sh.
#   cand_remote.sh deploy                 copy the kit (cand.sh, candlib.py, lanes.py copy, docker_ps_filtered.sh, check_wheel.py, select_tests.py, queue-post4.txt) to mini:~/cand-builds/kit, sha256 checked both sides
#   cand_remote.sh run ARGS...            cand.sh on the mini (check, fetch, guard, build, test, run, queue, status, stop, kill-switch, clean); CAND_UNTIL and CAND_* in the environment are passed
#   cand_remote.sh collect BRANCH         copy mini:~/cand-builds/<branch> (without work/ and wt/) to ./results/<branch> here
# The deploy needs no guard: it writes a few KB and starts nothing. Everything that builds or downloads goes through cand.sh, whose guard refuses while a cell or a lane runs.
set -u
export SSH_AUTH_SOCK=${SSH_AUTH_SOCK:-/run/user/1000/gcr/.ssh}
H=$(cd "$(dirname "$0")" && pwd)
M=${CAND_MINI:-mini}
K=cand-builds/kit
die() { echo "$*" >&2; exit "${2:-1}"; }
FILES="cand.sh candlib.py lanes.py docker_ps_filtered.sh check_wheel.py select_tests.py queue-post4.txt"
case ${1:-} in
deploy)
    ( cd "$H" && sha256sum $FILES > SHA256SUMS.kit.new && mv SHA256SUMS.kit.new SHA256SUMS.kit ) || die "sha256sum failed"
    ssh "$M" "mkdir -p $K" || die "ssh failed"
    for f in $FILES SHA256SUMS.kit; do rsync -a --checksum --rsync-path='nice -n 19 ionice -c3 rsync' "$H/$f" "$M:$K/" || die "rsync $f failed"; done
    ssh "$M" "cd $K && chmod +x cand.sh docker_ps_filtered.sh && sha256sum -c --quiet SHA256SUMS.kit" || die "a staged kit file differs from SHA256SUMS.kit"
    # the guard of the lane kit is reused as it is: say so when the copy of the lane kit on the mini (if any) is another version
    ssh "$M" "test ! -e ab-lanes/lanes.py || cmp -s ab-lanes/lanes.py $K/lanes.py" || echo "note: ~/ab-lanes/lanes.py differs from the lanes.py copied here: read both guards before trusting this kit's refusals"
    echo "deployed to $M:$K";;
run)
    shift
    envs=""
    for v in $(env | grep -o '^CAND_[A-Z_]*' | sort -u); do envs="$envs $v=$(printf '%q' "${!v}")"; done
    ssh "$M" "env$envs bash $K/cand.sh $(printf '%q ' "$@")"; exit $?;;
collect)
    B=${2:?branch}; mkdir -p "$H/results/$B" && rsync -a --exclude 'work/' --exclude 'wt/' "$M:cand-builds/$B/" "$H/results/$B/" && echo "collected into $H/results/$B"; exit $?;;
*) sed -n 2,7p "$0"; exit 2;;
esac

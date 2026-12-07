#!/usr/bin/env bash
# REMOVE WHEN: the mini lanes are retired. PREPARED 2026-11-14, NEVER RUN. Runs on the LAPTOP, only after the owner's word. Touches the mini only under ~/ab-lanes (and reads for the guard).
#   remote.sh guard            the refusal guard on the mini (lanes.py is piped through ssh, nothing is written there)
#   remote.sh deploy           guard first (refuses while the campaign is alive), then stage the kit, ab.py, the pilot study and the four pinned wheels (sha256 checked on both sides) into mini:~/ab-lanes, niced
#   remote.sh run CMD...       lanes.sh on the mini with the given arguments (preflight, prep, start, status, stop, kill-switch)
#   remote.sh collect RUN      copy mini:~/ab-lanes/runs/RUN (without work and tmp) to ./results/RUN here
#   remote.sh stage            deploy + deploy-qual WITHOUT the idle guard (LANE_REMOTE_DIR=ab-lanes-qual for a new dir): copy only, no job
#   remote.sh deploy-qual      stage the lane-qualification scripts (bwhog, e2_*, cell_recipe) into mini:~/ab-lanes/qual, sha256 checked, only while the guard is clean
set -u
export SSH_AUTH_SOCK=${SSH_AUTH_SOCK:-/run/user/1000/gcr/.ssh}
H=$(cd "$(dirname "$0")" && pwd); NB=$(cd "$H/../.." && pwd)
M=${LANE_MINI:-mini}; R=${LANE_REMOTE_DIR:-ab-lanes}
die() { echo "$*" >&2; exit "${2:-1}"; }
case ${1:-} in
guard) ssh "$M" 'python3 -I - guard' < "$H/lanes.py"; exit $?;;
run) shift; ssh "$M" "LANE_ROOT=\$HOME/$R bash $R/lanes.sh $(printf '%q ' "$@")"; exit $?;;   # ssh starts in the mini's home: pass paths relative to it (ab-lanes/studies/pilot)
collect)
  RUN=${2:?run id}; mkdir -p "$H/results/$RUN" && rsync -a --exclude 'work/' --exclude 'tmp/' --exclude 'lane*/work/' --exclude 'lane*/tmp/' "$M:$R/runs/$RUN/" "$H/results/$RUN/" && echo "collected into $H/results/$RUN"; exit $?;;
deploy)
  [ "${LANE_STAGE_NOW:-}" = 1 ] || ssh "$M" 'python3 -I - guard' < "$H/lanes.py" || die "REFUSED: the mini is not idle (a campaign stage, runner.py, driver, go-file waiter or container is alive); deploy waits (remote.sh stage copies without the guard)" 4
  ( . "$H/pilot/env.sh"
    A_N=$HOME/build-scratch/merged-wheels-pair-post2/native/$(basename "$WHL_A_native"); A_J=$HOME/build-scratch/merged-wheels-pair-post2/jvm/$(basename "$WHL_A_jvm")
    B_N=$HOME/build-scratch/post3-ci-gate/native/$(basename "$WHL_B_native"); B_J=$HOME/build-scratch/post3-ci-gate/jvm/$(basename "$WHL_B_jvm")
    for pair in "$A_N $SHA_A_native" "$A_J $SHA_A_jvm" "$B_N $SHA_B_native" "$B_J $SHA_B_jvm"; do set -- $pair; [ "$(sha256sum "$1" | cut -d' ' -f1)" = "$2" ] || die "laptop wheel $1 has another sha256 than the pin" 1; done
    ssh "$M" "mkdir -p $R/profiles $R/qual/generated $R/qual/e2 $R/studies/pilot $R/tools $R/runs $R/conf $R/work $R/tmp $R/uv-cache $R/wheels/A/native $R/wheels/A/jvm $R/wheels/B/native $R/wheels/B/jvm" || exit 1
    RS() { rsync -a --checksum --bwlimit=30000 --rsync-path='nice -n 19 ionice -c3 rsync' "$@"; }
    RS "$H/lanes.py" "$H/lanes.sh" "$H/laptop_lanes.sh" "$M:$R/" && RS "$H/profiles/mini.toml" "$H/profiles/laptop.toml" "$M:$R/profiles/" && RS "$NB/tools/ab.py" "$H/pilot/replicate.py" "$M:$R/tools/" && \
    RS "$H/pilot/post3_ab.py" "$H/pilot/score.py" "$H/pilot/run_one.sh" "$H/pilot/prep.sh" "$H/pilot/env.sh" "$H/pilot/study.json" "$H/pilot/SHA256SUMS" "$M:$R/studies/pilot/" && \
    RS "$A_N" "$M:$R/wheels/A/native/" && RS "$A_J" "$M:$R/wheels/A/jvm/" && RS "$B_N" "$M:$R/wheels/B/native/" && RS "$B_J" "$M:$R/wheels/B/jvm/" || die "rsync failed" 1
    printf '%s  wheels/A/native/%s\n%s  wheels/A/jvm/%s\n%s  wheels/B/native/%s\n%s  wheels/B/jvm/%s\n' "$SHA_A_native" "$(basename "$A_N")" "$SHA_A_jvm" "$(basename "$A_J")" "$SHA_B_native" "$(basename "$B_N")" "$SHA_B_jvm" "$(basename "$B_J")" \
      | ssh "$M" "cd $R && sha256sum -c --quiet" || die "a staged wheel has another sha256 on the mini" 1
    ssh "$M" "cd $R/studies/pilot && sha256sum -c --quiet SHA256SUMS && chmod +x run_one.sh prep.sh && cd ../.. && sha256sum lanes.py tools/ab.py" || die "staged study files differ from SHA256SUMS" 1
  ); exit $?;;
deploy-qual)
  [ "${LANE_STAGE_NOW:-}" = 1 ] || ssh "$M" 'python3 -I - guard' < "$H/lanes.py" || die "REFUSED: the mini is not idle; deploy-qual waits" 4
  Q=$(cd "$H/../lane-qualification-20261114" && pwd); FILES="bwhog.py cell_recipe.py e2_plan.py e2_score.py e2_run.py e2l_run.py e4a_run.py lane_chain.py laneset.py capacity.py hours.py e2_ranges.py e4_faults.py qual_record.py after_lean_then_lanes.sh e2_cells.json generated/e2-plan.json generated/e2l-plan.json generated/hours.json e2/ranges.json"
  ssh "$M" "mkdir -p $R/qual/generated $R/qual/e2" || exit 1
  for f in $FILES; do rsync -a --checksum --bwlimit=30000 --rsync-path='nice -n 19 ionice -c3 rsync' "$Q/$f" "$M:$R/qual/$f" || die "rsync $f failed" 1; done
  G2=$NB/repros/post3-glue-ab-laptop-20261114/gate2/ab-score.md; rsync -a --checksum --rsync-path='nice -n 19 ionice -c3 rsync' "$G2" "$M:$R/qual/gate2-ab-score.md" || die "rsync gate2 score failed" 1
  ( cd "$Q" && sha256sum $FILES; echo "$(sha256sum "$G2" | cut -d' ' -f1)  gate2-ab-score.md" ) | ssh "$M" "cd $R/qual && chmod +x after_lean_then_lanes.sh && sha256sum -c --quiet" || die "a staged qualification file has another sha256 on the mini" 1
  echo "staged $R/qual (the corunner study: e2_plan.py variant studies/pilot studies/pilot-corun --id e2-corun --rounds 100000, then e2_run.py run ...)"; exit 0;;
stage) LANE_STAGE_NOW=1 bash "$0" deploy && LANE_STAGE_NOW=1 bash "$0" deploy-qual; exit $?;;   # copies the kit, the profiles, the wheels and the qualification files WITHOUT the idle guard: niced, ionice idle, 30 MB/s, writes only under ~/$R, starts no job
*) sed -n 3,11p "$0"; exit 2;;
esac

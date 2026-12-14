#!/usr/bin/env bash
# REMOVE WHEN: the driver-hotpath-laptop study (README.md here) is reported or dropped.
# run_ab.sh: A = arcadedb-driver at upstream main 179f674, B = the rebased PR #109 branch (db9b10a), both editable worktrees (env.sh), sync facade, bound one-row reads (sql.read1, cy.read1) and update by key,
# against ArcadeDB 26.10.2 (image id pinned in env.sh), client and server container both pinned to cores 6,7. Protocol of ../native-ab-laptop-20261022/run_ab.sh: ABBA, round 0 dropped by ab.py, 12 rounds then +2 until
# every figure has >= 10 clean pairs, at most MAXR (default 20); each round holds the shared timed lock and moves the container to 6,7 only while it holds it. Exit 0 ALLDONE, 75 paused at the deadline, 1 refused.
# 2026-10-25 (ab3): (1) each run's .meta declares own_pids = the server container's containerd-shim pid: tools/ab.py then does not count the study's OWN server container as a second timed tree (ab2 round 0 was dropped as a
# COLLISION against drvhot-arcadedb itself, not against a previous study); NIGHT_OWN_PIDS keeps night_gate's pinned-tree wait from waiting on it. (2) The arm that runs second in a round no longer starts about 10 C hotter than the
# first (arms of 4-5 s heat the package by that much; ab.py's 5 C start-temperature rule dropped 18 of 20 pairs of ab2): cool() waits, at most 45 s, until the package is within 2 C of the first arm's start.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_COOL_CAP_S=${NIGHT_COOL_CAP_S:-45}   # 2026-10-25: the cooling that used to be cool() here is night_lib.sh's night_arm_gate (DECISIONS #214): second arm within 2 C of the first, at most 45 s (arms of seconds)
N=${NROUNDS:-12}; MAX=${MAXR:-20}; O=${OUT:-$H/ab}; case $O in /*) ;; *) O=$H/$O;; esac; mkdir -p "$O"; TOOLS=$H/../../tools; CPUS=${CPUS:-6,7}; T0=${CPUS%,*}; T1=${CPUS#*,}
[ "$(docker image inspect $IMG --format '{{.Id}}')" = "$IMG_ID" ] || { echo "image id changed"; exit 1; }
# Night queue (2026-10-23): start the server container here when it is not running (untimed, cores 4,5, before any round takes the lock), and remove it when this run ends, so no idle server sits on the laptop between nights.
[ "$(docker inspect -f '{{.State.Running}}' $NAME 2>/dev/null)" = true ] || { echo "$(date +%T) container $NAME not running: setup.sh"; bash "$H/setup.sh" || { echo "setup.sh failed"; exit 1; }; }
trap 'docker rm -f -v $NAME >/dev/null 2>&1' EXIT
for w in "$WT_A" "$WT_B"; do git -C "$w" diff --quiet HEAD -- . || { echo "worktree $w dirty"; exit 1; }; done
printf 'A upstream main %s\nB PR branch %s\nimage %s (%s)\nops %s calls %s warm %s; cpus %s; %s; %s\n' "$(git -C $WT_A rev-parse HEAD)" "$(git -C $WT_B rev-parse HEAD)" "$IMG" "$IMG_ID" "$OPS" "$CALLS" "$WARM" "$CPUS" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" > "$O/arms.txt"
docker logs $NAME 2>&1 | grep -m1 "ArcadeDB Server v" >> "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
temp() { night_temp_c || echo 0; }   # by thermal-zone TYPE (night_lib.sh)
analyse() { python3 "$H/to_jsonl.py" "$O"; : > "$O/ab.txt"
  for j in "$O"/fig-*.jsonl; do [ -e "$j" ] || continue; f=$(basename "$j" .jsonl)
    { echo "== $f"; python3 "$TOOLS/ab.py" "$j" --noise ~/build-scratch/laptop_noise.jsonl 2>&1; } >> "$O/ab.txt"; done; }
min_clean() { awk '/^==/{n++} /^clean pairs/{gsub(",","",$3); if (m=="" || $3+0<m) m=$3+0} END{print (n? (m==""?0:m) : 0)}' "$O/ab.txt"; }
shimpid() { ps -o ppid= -p "$(docker inspect -f '{{.State.Pid}}' $NAME 2>/dev/null)" 2>/dev/null | tr -d ' '; }   # the container's containerd-shim: the root the sampler names for the server
one() { local arm=$1 k=$2 f=$O/$1.$2; [ -s "$f.txt" ] && [ -s "$f.meta" ] && { night_arm_ref_from_meta "$f.meta"; return 0; }
  local t0 p0 m0 rc sp; sp=$(shimpid); export NIGHT_OWN_PIDS=$sp; [ "${GATE:-1}" = 1 ] && { night_arm_gate || return 1; }
  t0=$(date +%s.%N); p0=$(temp); m0=$(thr)
  GATE=0 REP=$k CPUS=$CPUS "$H/run_one.sh" "$arm" > "$f.txt"; rc=$?; [ $rc = 3 ] && return 1
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 )), \"own_pids\": [${sp:-}]}" > "$f.meta"; echo "$(date +%T) $arm round $k done"; }
pair() { local k=$1; night_take || { echo "$(date +%T) deadline: round $k not started"; exit 75; }
  docker update --cpuset-cpus "$CPUS" $NAME >/dev/null; sleep 5
  local first=A second=B; [ $((k % 2)) = 0 ] || { first=B; second=A; }
  { one $first $k && one $second $k; } || { docker update --cpuset-cpus 4,5 $NAME >/dev/null; night_release; rm -f "$O"/[AB].$k.txt "$O"/[AB].$k.meta; echo "$(date +%T) round $k dropped (deadline + 30 min)"; analyse; exit 75; }
  docker update --cpuset-cpus 4,5 $NAME >/dev/null; night_release; }
for k in $(seq 0 "$N"); do pair $k; done
analyse; k=$N
while [ "$k" -lt "$MAX" ]; do mc=$(min_clean); [ "${mc:-0}" -ge 10 ] && break; pair $((k + 1)); [ "$((k + 2))" -le "$MAX" ] && pair $((k + 2)); k=$((k + 2)); analyse; done
analyse; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt"; echo ALLDONE

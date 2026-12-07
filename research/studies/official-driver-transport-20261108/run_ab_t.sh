#!/usr/bin/env bash
# REMOVE WHEN: the study (README.md here) is reported or dropped.
# run_ab_t.sh (2026-11-08): ../official-driver-protocol-20261107/run_ab_v2.sh with these changes and nothing else. (1) Arms L X T Z (env.sh), client directory client-t ($ODT_CLIENT_DIR, a new name so an old ODP_CLIENT_DIR in the
# environment can never select the old client), one unit (native). (2) The drivers checked at start are X (wheels-released) and T (wheels-transport) by sha256, and envcheck.sh builds every arm's environment once (untimed, cores 14,15) and
# compares the installed driver file with the pin. (3) The v2 dry gate is kept: a real leg starts only when the scored 2-round dry run of THIS client is on disk ($DRY_OUT, default ab-native-t-dry): a RESULT for L X T Z in rounds 0 and 1 and no
# `answers differ` or `arm identity` line in its weak.txt (the scorer writes the transport-identity violations as `arm identity:` lines). (4) After each run, STATE-DRIFT stops the leg (as v2) and so does a RESULT whose `transport_used`
# is not the arm's (T http.client, L lean, X and Z httpx): a mis-built arm costs seconds, not two hours. (5) score_t.py runs through uv, not the system python3. (6) Extra rounds (+2 up to MAXR) only for WEAK, never for INVALID (README rule 5).
# Protocol of ../official-driver-protocol-20261107/run_ab.sh: ONE unit per OUT. A UNIT-ROUND = every arm once (fresh client process each), under ONE hold of the shared timed lock, arms in a rotated order (rotated by round/2, reversed on odd rounds),
# night_arm_gate before every run; the pairs (L -> T gating, X -> Z control, L -> X, T -> X) are formed afterwards by score_t.py from runs of the same round. Round 0 is dropped by ab.py. Rounds 0..12, then +2 at a time while the run is WEAK, cap MAXR (default 20).
# Exit 0 ALLDONE (ab-score.md says whether the unit is WEAK at the cap), 75 paused at the deadline, 1 refused. Env: UNIT, OUT, NROUNDS, MAXR, ARMS, CPUS, NIGHT_DRY=1 (dry run, no gates), NIGHT_LOCK, CALLS, WARM, DRY_OUT, SCORE_NOISE.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; . "$H/../laptop-night-queue-20261022/night_lib.sh"
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 43200 ))} NIGHT_COOL_CAP_S=${NIGHT_COOL_CAP_S:-90}
N=${NROUNDS:-12}; MAX=${MAXR:-20}; CALLS=${CALLS:-2000}; WARM=${WARM:-500}; T0=${CPUS%,*}; T1=${CPUS#*,}
O=${OUT:-ab-$UNIT-t}; case $O in /*) ;; *) O=$H/$O;; esac; mkdir -p "$O/ab"; D=$O/ab; TOOLS=$H/../../tools
CLIENT=${ODT_CLIENT_DIR:-client-t}; [ -s "$H/$CLIENT/speed_client.py" ] || { echo "client dir $CLIENT missing: stop"; exit 1; }
score_t() { uv run --no-project --no-config --python "$PY" $UVFLAGS python -I "$H/score_t.py" "$@"; }
# ---- pins: study files (README.md, both wheels, inputs), wheels, image ----
( cd "$H" && nice -n 19 sha256sum -c --quiet SHA256SUMS ) || { echo "pinned file changed: stop"; exit 1; }
# ---- a real leg waits for the scored dry run of this client ----
if [ -z "${NIGHT_DRY:-}" ]; then
  DRYD=$H/${DRY_OUT:-ab-native-t-dry}
  [ -s "$DRYD/ab-score.md" ] || { echo "dry gate: no scored dry run in $DRYD (run the dry line first): stop"; exit 1; }
  for a in L X T Z; do for k in 0 1; do grep -a -q "^RESULT" "$DRYD/ab/$a.$k.txt" 2> /dev/null || { echo "dry gate: dry run has no RESULT for arm $a round $k: stop"; exit 1; }; done; done
  ! grep -a -q -E "^(answers differ|arm identity)" "$DRYD/weak.txt" 2> /dev/null || { echo "dry gate: the dry run is INVALID on answers or identity (see $DRYD/weak.txt): stop"; exit 1; }
fi
for w in "$(arm_wheels X) $SHA_X" "$(arm_wheels T) $SHA_T"; do set -- $w
  [ "$(sha256sum < "$1" | cut -d' ' -f1)" = "$2" ] || { echo "wheel $1 sha256 differs from the pin: stop"; exit 1; }; done
"$H/envcheck.sh" > "$O/envcheck.txt" 2>&1 || { echo "envcheck failed (see $O/envcheck.txt): stop"; exit 1; }
[ "$(docker image inspect "$IMG" --format '{{.Id}}')" = "$IMG_ID" ] || { echo "image id of $IMG changed: stop"; exit 1; }
# ---- the server of this unit (untimed, idle cores) ----
[ "$(docker inspect -f '{{.State.Running}}' "$NAME" 2> /dev/null)" = true ] || { UNIT=$UNIT "$H/server.sh" start "$O" || { echo "server.sh failed"; exit 1; }
  ( cd "$H/inputs/harness" && "$H/uvrun.sh" L -c "import runpy, sys; sys.path.insert(0, '.'); runpy.run_path('setup_data.py', run_name='__main__')" ) 2>&1 | tail -3; }   # python -I drops the script directory from sys.path: put it back for `from common import *`
trap 'UNIT=$UNIT "$H/server.sh" stop' EXIT
[ -s "$O/ports.txt" ] || UNIT=$UNIT "$H/server.sh" probe "$O" > /dev/null
RUNARMS=""; for a in $ARMS; do p=$(arm_port "$a"); grep -q " $p up$" "$O/ports.txt" && RUNARMS="$RUNARMS $a" || echo "arm $a dropped on $UNIT: port $p is down" >> "$O/arms.txt"; done
set -- $RUNARMS; NA=$#; [ "$NA" -ge 4 ] || { echo "fewer than 4 arms can run: stop"; exit 1; }
{ echo "unit $UNIT image $IMG $IMG_ID engine build expected $ENGINE_BUILD"; echo "arms run:$RUNARMS"; echo "drivers X,Z $(arm_wheels X) $SHA_X init $INIT_SHA_X | T $(arm_wheels T) $SHA_T init $INIT_SHA_T"
  echo "libs $LIBS"; echo "cpus $CPUS calls $CALLS warm $WARM py $PY $(uname -r) $(grep -m1 'model name' /proc/cpuinfo)"; } >> "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
shimpid() { ps -o ppid= -p "$(docker inspect -f '{{.State.Pid}}' "$NAME" 2> /dev/null)" 2> /dev/null | tr -d ' '; }
arm_ops() { case $1 in L|X|T|Z) echo "ping,sql.noop,sql.read1,cy.read1,sql.read100,cy.read100,sql.read5000,ndjson.read5000,sql.update1,sql.tx1,sql.ins200,vec.sql,sql.bulk,cy.bulk";; esac; }
one() { local arm=$1 k=$2 f=$D/$1.$2 t0 p0 m0 rc sp cg want; [ -s "$f.txt" ] && [ -s "$f.meta" ] && { night_arm_ref_from_meta "$f.meta"; return 0; }
  sp=$(shimpid); export NIGHT_OWN_PIDS=$sp; night_arm_gate || return 1
  cg=/sys/fs/cgroup/system.slice/docker-$(docker inspect "$NAME" --format '{{.Id}}').scope/cpu.stat
  t0=$(date +%s.%N); p0=$(night_temp_c || echo 0); m0=$(thr)
  ( cd "$H" && taskset -c "$CPUS" nice -n 0 ./uvrun.sh "$arm" "$CLIENT/speed_client.py" "$arm" "$(arm_route "$arm")" "$k" "$cg" --ops "$(arm_ops "$arm")" --calls "$CALLS" --warm "$WARM" 2>&1 | grep -a -E '^RESULT|^Traceback|^[A-Za-z.]*(Error|Exception)' ) > "$f.txt"
  ! grep -a -q 'STATE-DRIFT' "$f.txt" || { echo "$(date +%T) $arm round $k: STATE-DRIFT, stop (see $f.txt)"; exit 1; }
  case $arm in T) want='"transport_used": "http.client"';; L) want='"transport_used": "lean"';; *) want='"transport_used": "httpx"';; esac   # (4) the witness of the arm's transport, written by the client from its live objects
  if grep -a -q '^RESULT' "$f.txt" && ! grep -a -q -F "$want" "$f.txt"; then echo "$(date +%T) $arm round $k: RESULT without $want, stop (see $f.txt)"; exit 1; fi
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 )), \"own_pids\": [${sp:-}]}" > "$f.meta"; echo "$(date +%T) $arm round $k done"; }
pair() { local k=$1 i s a arr=($RUNARMS); night_take || { echo "$(date +%T) deadline: round $k not started"; exit 75; }
  docker update --cpuset-cpus "$CPUS" "$NAME" > /dev/null; sleep 5
  s=$(( (k / 2) % NA )); arr=("${arr[@]:s}" "${arr[@]:0:s}"); [ $((k % 2)) = 0 ] || { local rev=(); for ((i=${#arr[@]}-1;i>=0;i--)); do rev+=("${arr[i]}"); done; arr=("${rev[@]}"); }
  for a in "${arr[@]}"; do one "$a" "$k" || { docker update --cpuset-cpus "$IDLE_CPUS" "$NAME" > /dev/null; night_release; rm -f "$D"/*."$k".txt "$D"/*."$k".meta; echo "$(date +%T) round $k dropped whole (deadline + 30 min)"; exit 75; }; done
  docker update --cpuset-cpus "$IDLE_CPUS" "$NAME" > /dev/null; night_release; }
for k in $(seq 0 "$N"); do pair "$k"; done
score_t "$O" > /dev/null; k=$N
while [ -s "$O/weak.txt" ] && [ ! -s "$O/invalid.txt" ] && [ "$k" -lt "$MAX" ]; do pair $((k + 1)); [ "$((k + 2))" -le "$MAX" ] && pair $((k + 2)); k=$((k + 2)); score_t "$O" > /dev/null; done   # (6) +2 rounds only for WEAK
score_t "$O" | tail -5; echo ALLDONE

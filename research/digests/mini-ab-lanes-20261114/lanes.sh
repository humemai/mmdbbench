#!/usr/bin/env bash
# REMOVE WHEN: the mini lanes are retired or the campaign ends (December 2026). PREPARED 2026-11-14, NEVER RUN ON THE MINI.
# lanes.sh: runs ON THE MINI as user tk, only after the owner's word and only while the campaign is idle (README.md here). Writes only under $ROOT (default ~/ab-lanes).
#   lanes.sh guard                      the refusal guard alone (exit 1 + reasons while a campaign stage, runner.py, post3 or cratedb driver, a waited-on go file or a container is alive)
#   lanes.sh preflight [N] [MEM_GB]     read-only checks and one tiny memory-capped scope; exit 0 = every check passed
#   lanes.sh plan SEED [N]              the layout and the seeded offsets (no side effect)
#   lanes.sh prep STUDY_DIR             the study's own prep.sh (unpack and hash wheels, warm the uv cache under $ROOT), niced on the harness cores
#   lanes.sh start --study DIR --run ID --seed S --until 'YYYY-MM-DD HH:MM' [--lanes N] [--set NAME] [--mem-gb G]
#   lanes.sh status [ID]                one line per lane
#   lanes.sh stop ID                    kill switch for one run, then a kill of whatever is left
#   lanes.sh kill-switch on|off         $ROOT/STOP: every run stops within seconds, none starts (the campaign side may touch it too)
#   lanes.sh profile-check              the HOST PROFILE (LANE_PROFILE or profiles/<hostname>.toml) against this host's real topology (K4)
#   lanes.sh job-cpus --class bulk [--cores 14,15]   the cpus a job of that class gets; a core request must lie inside the class's lane, else ADMIT REFUSED and exit 4 (DECISIONS #353)
#   lanes.sh start ... [--corunner] [--only 2,3] [--lane-map 2=1,3=2] [--rounds R] [--calibration RUN]   co-runner mode (K3): lanes as steady load, no scoring, offsets 0
#   lanes.sh solo-admit JOB [--pid N] [--ttl S] [--calibration RUN] | solo-release JOB   a solo job asks to start beside lanes: exit 4 and ADMIT REFUSED while lanes or co-runners are alive (G14)
#   lanes.sh calibration open --run ID --pid N --ttl S --regex RX [--container NAME] | close     calibration mode of the guard (K1)
set -u
H=$(cd "$(dirname "$0")" && pwd)
ROOT=${LANE_ROOT:-$HOME/ab-lanes}; export LANE_ROOT=$ROOT
PY=${LANE_PYTHON:-python3}
MAX_HOURS=${LANE_MAX_HOURS:-14}
L() { "$PY" -I "$H/lanes.py" "$@"; }
die() { echo "$*" >&2; exit "${2:-1}"; }
harness_cpus() { L topology | "$PY" -I -c 'import json,sys; print(",".join(str(c) for c in json.load(sys.stdin)["harness_cpus"]))'; }
PIN=()
set_pin() { PIN=(); [ -n "${LANE_NOPIN:-}" ] || PIN=(taskset -c "$(harness_cpus)"); }

cmd=${1:-}; [ $# -gt 0 ] && shift
case $cmd in
guard) L guard; exit $?;;
plan) L plan --seed "${1:?seed}" --lanes "${2:-3}"; exit $?;;
preflight)
  N=${1:-3}; MEM=${2:-12}; bad=0
  ok() { echo "PASS  $*"; }; no() { echo "FAIL  $*"; bad=1; }
  mkdir -p "$ROOT"/{runs,studies,tools,wheels,work,tmp,conf,uv-cache} || no "cannot create $ROOT"
  if g=$(L guard); then ok "guard: no campaign work alive"; else no "guard refuses: $g"; fi
  [ ! -e "$ROOT/STOP" ] && ok "no kill switch file" || no "$ROOT/STOP exists"
  if pc=$(L profile-check); then ok "$(echo "$pc" | tail -1)"; [ "$(echo "$pc" | grep -c "^WARN")" -eq 0 ] || echo "$pc" | grep "^WARN"; else no "host profile refused: $(echo "$pc" | tr '\n' ' ')"; fi
  top=$(L topology --lanes "$N") && echo "$top" | "$PY" -I -c 'import json,sys; t=json.load(sys.stdin); print("INFO  lanes", t["lanes"], "idle siblings", t["idle_siblings"], "harness", t["harness_cpus"], "n_max", t["n_max"]); sys.exit(1 if t["layout_problems"] else 0)' && ok "layout: $N lanes disjoint, no SMT siblings shared, harness on E cores" || no "layout problem for $N lanes"
  av=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo); need=$(( N * MEM + ${LANE_HEADROOM_GB:-8} ))
  [ "$av" -ge "$need" ] && ok "MemAvailable ${av} GiB >= $need GiB ($N lanes x $MEM GiB + 8 GiB headroom)" || no "MemAvailable ${av} GiB < $need GiB"
  df=$(df --output=avail -BG "$ROOT" | tail -1 | tr -dc 0-9); [ "$df" -ge 5 ] && ok "disk free ${df} GiB at $ROOT" || no "disk free ${df} GiB < 5"
  if [ -z "${LANE_FAKE:-}" ]; then
    systemd-run --user --scope --quiet --collect -p MemoryMax=64M -p MemorySwapMax=0 -- true && ok "systemd-run --user --scope with MemoryMax works" || no "no memory-capped user scope: a lane cannot be bounded (stop: do not start)"
    "$HOME/.local/bin/uv" --version > /dev/null 2>&1 && ok "uv present ($("$HOME/.local/bin/uv" --version))" || no "uv missing"
    ls -d /sys/class/hwmon/hwmon*/name > /dev/null 2>&1 && grep -qx coretemp /sys/class/hwmon/hwmon*/name && ok "package temperature sensor (hwmon coretemp) found" || no "no coretemp hwmon"
  fi
  "$PY" -I -c "compile(open('$H/lanes.py').read(), 'lanes.py', 'exec')" && ok "lanes.py compiles with $($PY --version)" || no "lanes.py does not compile here"
  exit $bad;;
prep)
  S=${1:?study dir}; L guard || die "REFUSED: prep copies wheels and warms caches, it waits for an idle campaign" 4
  set_pin; exec ${PIN[@]+"${PIN[@]}"} nice -n 19 bash "$S/prep.sh";;
kill-switch)
  case ${1:-} in on) mkdir -p "$ROOT" && : > "$ROOT/STOP" && echo "kill switch ON: $ROOT/STOP";; off) rm -f "$ROOT/STOP" && echo "kill switch off";; *) die "kill-switch on|off";; esac; exit 0;;
status)
  if [ -n "${1:-}" ]; then L status --run-dir "$ROOT/runs/$1"; else ls -1 "$ROOT/runs" 2> /dev/null; [ -e "$ROOT/STOP" ] && echo "KILL SWITCH ON"; fi; exit 0;;
stop)
  ID=${1:?run id}; R=$ROOT/runs/$ID; [ -d "$R" ] || die "no run $R"
  : > "$R/STOP"; t0=$SECONDS
  while [ $((SECONDS - t0)) -lt 90 ]; do
    w=$(cat "$R/watch.pid" 2> /dev/null); { [ -n "$w" ] && [ -e "/proc/$w" ]; } || break; sleep 2
  done
  L kill-run --run-dir "$R"; rc=$?; L status --run-dir "$R"; exit $rc;;
start)
  STUDY= RUN= SEED= UNTIL= SET= LANES=3 MEM=12 COR= ONLY= RNDS= CAL= LMAP=
  while [ $# -gt 0 ]; do case $1 in --corunner) COR=1; shift; continue;; --study) STUDY=$2;; --run) RUN=$2;; --seed) SEED=$2;; --until) UNTIL=$2;; --set) SET=$2;; --lanes) LANES=$2;; --mem-gb) MEM=$2;; --only) ONLY=$2;; --rounds) RNDS=$2;; --calibration) CAL=$2;; --lane-map) LMAP=$2;; *) die "unknown option $1";; esac; shift 2; done
  [ -n "$STUDY" ] && [ -n "$RUN" ] && [ -n "$SEED" ] && [ -n "$UNTIL" ] || die "start needs --study --run --seed --until (the dead-man deadline is mandatory)"
  [ -d "$STUDY" ] || die "no study folder $STUDY"
  [ ! -e "$ROOT/STOP" ] || die "REFUSED: kill switch $ROOT/STOP exists (lanes.sh kill-switch off, on the owner's word)" 4
  UE=$(date -d "$UNTIL" +%s) || die "cannot read --until '$UNTIL'"
  [ "$UE" -gt "$(date +%s)" ] || die "--until is in the past"
  [ $(( UE - $(date +%s) )) -le $(( MAX_HOURS * 3600 )) ] || die "--until is more than $MAX_HOURS h away (the dead-man deadline is a safety, LANE_MAX_HOURS raises it)"
  g=$(L guard) || { echo "$g" >&2; die "REFUSED: the campaign is not idle" 4; }
  R=$ROOT/runs/$RUN
  av=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo); NLN=$LANES; [ -z "$ONLY" ] || NLN=$(echo "$ONLY" | tr ',' ' ' | wc -w); need=$(( NLN * MEM + ${LANE_HEADROOM_GB:-8} )); [ "$av" -ge "$need" ] || die "REFUSED: MemAvailable ${av} GiB < $need GiB"
  L plan-write --study "$STUDY" --run-dir "$R" --lanes "$LANES" --seed "$SEED" --until "$UE" --mem-gb "$MEM" ${SET:+--set "$SET"} ${COR:+--corunner} ${ONLY:+--only "$ONLY"} ${RNDS:+--rounds "$RNDS"} ${CAL:+--calibration "$CAL"} ${LMAP:+--lane-map "$LMAP"} || exit 1
  set_pin; mkdir -p "$R/noise"
  setsid nohup ${PIN[@]+"${PIN[@]}"} "$PY" -I "$H/lanes.py" noise --run-dir "$R" --every "${LANE_NOISE_EVERY:-2}" > "$R/noise.out" 2>&1 < /dev/null &
  LANE_NUMS=$(L plan-lanes --run-dir "$R"); NL=$(echo $LANE_NUMS | wc -w)
  for k in $LANE_NUMS; do
    setsid nohup ${PIN[@]+"${PIN[@]}"} "$PY" -I "$H/lanes.py" run --run-dir "$R" --lane "$k" > "$R/lane$k.out" 2>&1 < /dev/null &
  done
  setsid nohup ${PIN[@]+"${PIN[@]}"} "$PY" -I "$H/lanes.py" watch --run-dir "$R" > "$R/watch.out" 2>&1 < /dev/null &
  t0=$SECONDS; while [ $((SECONDS - t0)) -lt 20 ]; do n=$(ls "$R"/lane*/orch.pid 2> /dev/null | wc -l); [ "$n" -ge "$NL" ] && [ -s "$R/watch.pid" ] && break; sleep 1; done
  echo "started $NL lane(s) of run $RUN until $UNTIL; status: lanes.sh status $RUN; stop: lanes.sh stop $RUN"; L status --run-dir "$R"; exit 0;;
profile-check) L profile-check; exit $?;;
job-cpus) L job-cpus "$@"; exit $?;;
solo-admit) J=${1:?job}; shift; L solo-admit --job "$J" "$@"; exit $?;;
solo-release) L solo-release --job "${1:?job}"; exit $?;;
calibration) sub=${1:?open or close}; shift; case $sub in open) L calibration-open "$@";; close) L calibration-close;; *) die "calibration open or close";; esac; exit $?;;
*) sed -n 3,19p "$0"; exit 2;;
esac

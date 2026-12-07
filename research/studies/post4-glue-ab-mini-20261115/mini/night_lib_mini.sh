# night_lib_mini.sh: the MINI's night_lib.sh. mini_deploy.sh installs this file on the mini at repros/laptop-night-queue-20261022/night_lib.sh, the path that run_ab.sh sources
# (run_ab.sh itself stays byte for byte as registered in SHA256SUMS). REMOVE WHEN: the native-update-bisect study is finished.
# Same function names and meaning as the laptop's night_lib.sh (night_take, night_release, night_arm_gate, night_gate, night_temp_c, night_cool_to), with the mini's gates:
#   no kill-switch file (STOP), the dead-man deadline, turbo OFF (intel_pstate/no_turbo = 1, else exit 4), the lane kit's guard clean apart from the study's own solo lease, the 70 C package start gate (poll 10 s, cap 900 s, then go on and record),
#   then the laptop's equalisation of the start temperature of the arms of one lock hold (within 2 C of the first arm, cap 120 s). The laptop's quiet_build flag, quiet_gate.py and timed_idle.py do not exist here.
# Needs, exported by mini_run.sh: MINI_ROOT, MINI_KIT, MINI_JOB, LANE_ROOT, CPUS (run_ab.sh exports it), optional MINI_GATE_LOG, MINI_OUT_DIR. NIGHT_DRY=1: no gates (mini_dry.sh).
NIGHT_LOCK=${NIGHT_LOCK:-${MINI_ROOT:?mini_env.sh not sourced}/timed.lock}     # flock(1) target, fd 8 inside the study: one study round at a time, and a second copy of this study cannot time beside the first
NIGHT_ARM_REF_C=
night_pkg_thermal() { # the package sensor the lane kit reads: hwmon coretemp temp1_input (Package id 0); the x86_pkg_temp thermal zone as the fallback (same sensor)
  local h; for h in /sys/class/hwmon/hwmon*; do [ "$(cat "$h/name" 2> /dev/null)" = coretemp ] && [ -r "$h/temp1_input" ] && { echo "$h/temp1_input"; return; }; done
  echo /sys/class/thermal/thermal_zone1/temp; }
NIGHT_THERMAL=${NIGHT_THERMAL:-$(night_pkg_thermal)}
night_now() { date +%s; }
night_stop_requested() { # prints the first kill-switch file that exists and returns 0
  local f; for f in "$MINI_ROOT/STOP" "${LANE_ROOT:-$HOME/ab-lanes}/STOP" "${MINI_OUT_DIR:-/nonexistent}/STOP"; do [ -e "$f" ] && { echo "$f"; return 0; }; done; return 1; }
night_guard_other() { # prints the guard's reasons except the study's own solo lease and returns 1 when there are any (or when the guard printed no verdict: fails closed)
  local out rest
  out=$(python3 -I "$MINI_KIT/lanes.py" guard 2>&1)
  rest=$(printf '%s\n' "$out" | grep '^REFUSED: ' | grep -vF "lease held by job ${MINI_JOB:-native-update-bisect} (pid" || true)
  [ -z "$rest" ] || { printf '%s\n' "$rest"; return 1; }
  printf '%s\n' "$out" | grep -q '^guard: ' || { echo "REFUSED: the guard printed no verdict (fails closed): $(printf '%s' "$out" | head -c 200)"; return 1; }
  return 0; }
night_take() { # night_take: wait for the lock (fd 8); return 1 when the deadline passes or a kill-switch file appears first. Call once per round, night_release after it.
  exec 8>"$NIGHT_LOCK"
  while :; do
    [ "$(night_now)" -ge "${NIGHT_DEADLINE:-0}" ] && { exec 8>&-; return 1; }
    night_stop_requested > /dev/null && { exec 8>&-; return 1; }
    if flock -w 30 8; then NIGHT_ARM_REF_C=; return 0; fi
  done
}
night_release() { flock -u 8 2> /dev/null; exec 8>&-; NIGHT_ARM_REF_C=; }
night_temp_c() { # package temperature in whole C; status 1 and no output when the sensor cannot be read (every caller fails open)
  local m; m=$(cat "$NIGHT_THERMAL" 2> /dev/null) || return 1; case $m in ''|*[!0-9]*) return 1;; esac; echo $((m / 1000)); }
night_gate() { # before every timed arm; returns 1 (the caller drops the round, the study exits 75 and can be resumed) on a kill switch, the deadline + 30 min or a refusing guard; exit 4 when turbo is on
  [ -n "${NIGHT_DRY:-}" ] && return 0
  local hard=$(( ${NIGHT_DEADLINE:-0} + 1800 )) f why g0=$SECONDS t= w
  if f=$(night_stop_requested); then echo "$(date +%T) night_gate: kill switch $f: no arm starts" >&2; return 1; fi
  [ "$(night_now)" -ge "$hard" ] && return 1
  [ "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2> /dev/null)" = 1 ] || { echo "$(date +%T) night_gate: intel_pstate/no_turbo is not 1: turbo is on, refusing to time" >&2; exit 4; }
  if ! why=$(night_guard_other); then echo "$(date +%T) night_gate: the guard refuses, no arm starts: $(printf '%s' "$why" | head -3 | tr '\n' ' ')" >&2; return 1; fi
  while t=$(night_temp_c) && [ "$t" -gt "${MINI_TEMP_LIMIT_C:-70}" ] && [ $((SECONDS - g0)) -lt "${MINI_TEMP_CAP_S:-900}" ]; do
    night_stop_requested > /dev/null && return 1
    [ "$(night_now)" -ge "$hard" ] && return 1
    sleep 10
  done
  w=$((SECONDS - g0))
  echo "$(date -Is) gate: waited ${w}s, package ${t:-na} C (limit ${MINI_TEMP_LIMIT_C:-70} C, cap ${MINI_TEMP_CAP_S:-900} s), gate_ok=$([ -z "$t" ] || [ "$t" -le "${MINI_TEMP_LIMIT_C:-70}" ] && echo true || echo false)" >> "${MINI_GATE_LOG:-/dev/null}"
  return 0
}
night_cool_to() { # night_cool_to REF_C [TOL_C=2] [CAP_S=120]: as the laptop's; never fails, never hangs; it only cools
  local ref=$1 tol=${2:-2} cap=${3:-120} c0=$SECONDS t note=
  t=$(night_temp_c) || return 0
  while [ "$t" -gt $((ref + tol)) ] && [ $((SECONDS - c0)) -lt "$cap" ]; do sleep "${NIGHT_COOL_POLL_S:-1}"; t=$(night_temp_c) || return 0; done
  [ "$t" -gt $((ref + tol)) ] && note=", cap reached: going on, ab.py drops the pair if the start temperatures stay more than 5 C apart"
  [ "$t" -lt $((ref - tol)) ] && note=", below the reference (not heated)"
  echo "$(date +%T) night_cool_to: package $t C, reference $ref C (+/- $tol C), waited $((SECONDS - c0)) s of at most $cap s$note" >&2; return 0
}
night_arm_ref_from_meta() { [ -n "${NIGHT_ARM_REF_C:-}" ] || NIGHT_ARM_REF_C=$(sed -n 's/.*"pkg_c": *\([0-9][0-9]*\).*/\1/p' "$1" 2> /dev/null | head -1); return 0; }
night_arm_gate() { # call INSTEAD of night_gate before every timed ARM; also logs the turbo, governor and frequency read-back of the two pinned threads at the start of every arm (the end of an arm is the start line of the next)
  night_gate || return 1
  if [ -z "${NIGHT_DRY:-}" ] && [ "${NIGHT_COOL:-1}" != 0 ]; then
    [ -n "${NIGHT_ARM_REF_C:-}" ] && night_cool_to "$NIGHT_ARM_REF_C" "${NIGHT_COOL_TOL_C:-2}" "${NIGHT_COOL_CAP_S:-120}"
    NIGHT_ARM_START_C=$(night_temp_c) || NIGHT_ARM_START_C=
    [ -n "${NIGHT_ARM_REF_C:-}" ] || NIGHT_ARM_REF_C=$NIGHT_ARM_START_C
  fi
  if [ -z "${NIGHT_DRY:-}" ]; then
    local c a="${CPUS:-}" line="$(date -Is) arm start: no_turbo=$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2> /dev/null) pkg_c=$(night_temp_c || echo na)"
    for c in ${a//,/ }; do line="$line cpu$c gov=$(cat /sys/devices/system/cpu/cpu$c/cpufreq/scaling_governor 2> /dev/null) epp=$(cat /sys/devices/system/cpu/cpu$c/cpufreq/energy_performance_preference 2> /dev/null) cur_khz=$(cat /sys/devices/system/cpu/cpu$c/cpufreq/scaling_cur_freq 2> /dev/null)"; done
    echo "$line" >> "${MINI_GATE_LOG:-/dev/null}"
  fi
  return 0
}

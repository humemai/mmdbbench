# sourced by pair_ab.sh: the five functions the pair runner used from night_lib.sh of ../laptop-night-queue-20261022, kept under their names. The shared timed lock is held by run_ab.sh for the whole run, so a round takes no lock here.
# KIT_DEADLINE (epoch s, 0 = none): no round starts after it (pair_ab.sh exits 75). KIT_NOGATE=1 (smoke and dry runs): no temperature wait.
night_temp_c() { local h; for h in /sys/class/hwmon/hwmon*; do [ "$(cat "$h/name" 2> /dev/null)" = coretemp ] && { echo $(( $(cat "$h/temp1_input") / 1000 )); return 0; }; done; return 1; }
night_take() { [ "${KIT_DEADLINE:-0}" = 0 ] || [ "$(date +%s)" -lt "$KIT_DEADLINE" ]; }
night_release() { NIGHT_ARM_REF_C=; return 0; }
night_arm_gate() { # wait until the package is at most KIT_GATE_C (and, after the first run of a round, at most 2 C above that run's start), at most KIT_GATE_CAP_S s; never fails
  local limit=${KIT_GATE_C:-70} cap=${KIT_GATE_CAP_S:-180} t0 now
  [ "${KIT_NOGATE:-0}" = 1 ] && return 0
  [ -n "${NIGHT_ARM_REF_C:-}" ] && [ $((NIGHT_ARM_REF_C + 2)) -lt "$limit" ] && limit=$((NIGHT_ARM_REF_C + 2))
  t0=$(date +%s); while now=$(night_temp_c) && [ "$now" -gt "$limit" ] && [ $(( $(date +%s) - t0 )) -lt "$cap" ]; do sleep 2; done
  [ -n "${NIGHT_ARM_REF_C:-}" ] || NIGHT_ARM_REF_C=$(night_temp_c || echo 0); return 0; }
night_arm_ref_from_meta() { [ -n "${NIGHT_ARM_REF_C:-}" ] || NIGHT_ARM_REF_C=$(sed -n 's/.*"pkg_c": *\([0-9]*\).*/\1/p' "$1" | head -n 1); return 0; }

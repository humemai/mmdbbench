#!/usr/bin/env bash
# run_all.sh STAGE: one stage of the study, resumable only by deleting its marker (a stage re-runs from its start; its OUT directory is NOT cleared: results are appended, so a rerun needs a new OUT).
# GATE: every stage ends with exactly one marker, <stage>.OK or <stage>.FAILED (gate_* in env.sh), also when it refuses to start (exit 3, FAILED says which marker was missing) or is killed (TERM, INT, HUP) or exits unexpectedly: a job runner that waits on `either marker` must never wait for a marker that cannot come.
#   prep   compile + templates (prep.sh)                                                                    -> markers/prep.OK | prep.FAILED
#   dry    plumbing only (2 iterations per kill point on the first JDK, one 15 s cell, one 15 s many cell); numbers are not data -> markers/dry.OK | dry.FAILED
#   a      study A: per JDK (JDKS order): calibration, then each kill point A_KPS x A_ITERS valid kills         -> markers/a.OK | a.FAILED
#   b      study B: per JDK: the heavy and light cells (B_REPS reps, reps interleaved), then the no-writer controls of amendment A8 (one per size, B_CONTROL_SAMPLES self-queries), then the many-small-indexes cells -> markers/b.OK | b.FAILED
# Every java process runs under `taskset -c $CPUS` (default: the cpus this process may use). a, b and dry refuse (exit 3, with a FAILED marker) unless markers/prep.OK exists; a and b also need markers/dry.OK. Smoke knobs (defaults unchanged): DRY_JDKS, DRY_A_ITERS, DRY_A_CONTROL_ITERS, DRY_A_KPS, DRY_B_SECS, DRY_MANY_SECS; BASE, CPUS, HEAP_A and HEAP_B can be set from outside.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
ST=${1:?usage: run_all.sh prep|dry|a|b}
case $ST in prep|dry|a|b) ;; *) echo "run_all.sh: unknown stage '$ST' (prep|dry|a|b)" >&2; exit 2;; esac
[ "$ST" = prep ] && exec bash "$H/prep.sh"
gate_begin "$ST"
[ -e "$MK/prep.OK" ] || { echo "run_all.sh: $MK/prep.OK missing: not starting $ST" >&2; gate_fail "refused: prep.OK missing"; exit 3; }
case $ST in a|b) [ -e "$MK/dry.OK" ] || { echo "run_all.sh: $MK/dry.OK missing: the dry run did not pass, not starting $ST" >&2; gate_fail "refused: dry.OK missing"; exit 3; };; esac
OUT=${OUT:-$H/out-$ST}; WORK=$BASE/work-$ST; mkdir -p "$OUT" "$WORK"
CP=$(cp_of); fail=0
{ date -Is; uname -a; lscpu | grep -E 'Model name|Thread|Core|Socket|MHz|L2|L3'; echo "no_turbo=$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null)"; echo "cpus=$CPUS"; echo "load: $(cat /proc/loadavg)"; free -m | head -2
  echo "engine_jar_sha256 $(sha256sum < "$ENGINE_JAR" | cut -d' ' -f1)"; sha256sum "$H"/src/*.java; } > "$OUT/host.txt"
case $ST in
  dry) JDKS=${DRY_JDKS:-${JDKS%% *}}; A_ITERS=${DRY_A_ITERS:-2}; A_CONTROL_ITERS=${DRY_A_CONTROL_ITERS:-6}; A_KPS=${DRY_A_KPS:-$A_KPS}; B_REPS=1; B_SECS=${DRY_B_SECS:-15}; MANY_SECS=${DRY_MANY_SECS:-15}; B_SIZES=1000; LIGHT_SIZES=""; MANY_M="4"; B_CONTROL_SAMPLES=${DRY_B_CONTROL_SAMPLES:-50};;
esac
jrun() { # jrun JDK CLASS HEAP OUTFILE ERRFILE [-Dextra...] -- ARGS...
  local v=$1 cls=$2 heap=$3 of=$4 ef=$5; shift 5; local extra=(); while [ "$1" != -- ]; do extra+=("$1"); shift; done; shift
  # shellcheck disable=SC2046,SC2086
  timeout 1800 taskset -c "$CPUS" "$(jdkdir "$v")/bin/java" $(jflags_of "$v" "$heap") "${extra[@]}" -Dvcc.engine.build="$ENGINE_BUILD" -cp "$CP:$BASE/classes$v" "$cls" "$@" > "$of" 2> "$ef"
}
if [ "$ST" = a ] || [ "$ST" = dry ]; then
  for v in $JDKS; do
    tmpl=$BASE/tmpl/a-n$A_N0; res=$OUT/results-jdk$v.txt; JF=$(jflags_of "$v" "$HEAP_A")
    drv() { # drv KP ITERS [extra -D]
      local kp=$1 it=$2; shift 2
      timeout 7200 taskset -c "$CPUS" "$(jdkdir "$v")/bin/java" -Xmx128m -cp "$CP:$BASE/classes$v" "-Dvcc.java=$(jdkdir "$v")/bin/java" "-Dvcc.jflags=$JF" "-Dvcc.cp=$CP:$BASE/classes$v" \
        -Dvcc.engine.build="$ENGINE_BUILD" "$@" CrashStudy drive "$v" "$kp" "$it" "$tmpl" "$WORK/jdk$v" "$A_N0" "$res" >> "$OUT/drive-jdk$v.out" 2>> "$OUT/drive-jdk$v.err"
    }
    drv calib 5 || { echo "calibration failed on jdk $v"; fail=$((fail+1)); }
    D=$(grep -h '^D_MS=' "$res" | tail -1 | sed 's/^D_MS=\([0-9-]*\).*/\1/'); [ -n "$D" ] && [ "$D" -gt 0 ] 2> /dev/null || { echo "no usable calibration D on jdk $v (got '${D:-}')"; fail=$((fail+1)); D=1500; }
    echo "$(date +%T) jdk $v calibrated D_MS=$D"
    for kp in $A_KPS; do
      it=$A_ITERS; [ "$kp" != control ] || it=$A_CONTROL_ITERS   # amendment A5: 40 control runs per JDK
      drv "$kp" "$it" "-Dvcc.D=$D"; rc=$?
      echo "$(date +%T) jdk $v kp $kp rc $rc"; [ $rc = 0 ] || fail=$((fail+1))
    done
  done
fi
if [ "$ST" = b ] || [ "$ST" = dry ]; then
  for v in $JDKS; do
    mkdir -p "$OUT/jdk$v"
    cellrun() { # cellrun LABEL TEMPLATE W R SECS N0
      local label=$1 t=$2 w=$3 r=$4 s=$5 n=$6 d=$WORK/jdk$v-$1
      rm -rf "$d" && cp -r "$t" "$d" || { fail=$((fail+1)); return; }
      jrun "$v" ConcStudy "$HEAP_B" "$OUT/jdk$v/$label.txt" "$OUT/jdk$v/$label.err" -- cell "$d" "$w" "$r" "$s" "$n" "$label"; local rc=$?
      echo "$(date +%T) jdk $v cell $label rc $rc"; [ $rc = 0 ] || fail=$((fail+1)); rm -rf "$d"
    }
    for rep in $(seq 1 "$B_REPS"); do
      for n in $B_SIZES; do cellrun "h-n$n-r$rep" "$BASE/tmpl/b-n$n" 4 4 "$B_SECS" "$n"; done
      for n in $LIGHT_SIZES; do cellrun "l-n$n-r$rep" "$BASE/tmpl/b-n$n" 1 1 "$B_SECS" "$n"; done
    done
    # amendment A8: the no-writer control of the approximate self-recall, one per size and JDK, on a fresh copy of the template (nothing writes, reads concurrently or rebuilds)
    for n in $B_SIZES; do
      label="control-n$n"; d=$WORK/jdk$v-$label
      rm -rf "$d" && cp -r "$BASE/tmpl/b-n$n" "$d" || { fail=$((fail+1)); continue; }
      jrun "$v" ConcStudy "$HEAP_B" "$OUT/jdk$v/$label.control" "$OUT/jdk$v/$label.err" -- control "$d" "$n" "$B_CONTROL_SAMPLES" "$label"; rc=$?
      echo "$(date +%T) jdk $v control $label rc $rc"; [ $rc = 0 ] || fail=$((fail+1)); rm -rf "$d"
    done
    for rep in $(seq 1 "$B_REPS"); do
      for m in $MANY_M; do
        perms="1"; [ "$m" -gt 1 ] && perms="1 4"
        for p in $perms; do
          label="m-M$m-p$p-r$rep"; d=$WORK/jdk$v-$label
          jrun "$v" ConcStudy "$HEAP_B" "$OUT/jdk$v/$label.txt" "$OUT/jdk$v/$label.err" "-Darcadedb.vectorIndex.maxConcurrentRebuilds=$p" -- many "$d" "$m" "$MANY_SECS" "$label"; rc=$?
          echo "$(date +%T) jdk $v many $label rc $rc"; [ $rc = 0 ] || fail=$((fail+1)); rm -rf "$d"
        done
      done
    done
  done
fi
if [ $fail = 0 ]; then gate_ok; else gate_fail "$fail failures"; fi
echo "run_all $ST: fail=$fail"; exit $((fail > 0))

#!/usr/bin/env bash
# REMOVE WHEN: the mini lane studies (native-ab-20261022, jvm-aot-ab-20261022) are finished and fetched. One copy per study folder, identical bytes. Source it from mini_env.sh; it starts nothing.
# Shared by the two mini lane drivers. The caller (mini_env.sh) sets H (study dir), STUDY, TAG, LANE, RUN_ONE, ROUNDS/MAXR (defaults below). Needs the framework: ~/ab-2610 (lib/stage_lib.sh, tools/ab.py, quiet_gate.py, mini_noise.py).
LH=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
. "$HOME/ab-2610/lib/stage_lib.sh"     # AB, NOISE, S (STATUS.txt), say, sampler_alive, start_sampler, deadline_passed
AB_HELPERS=${LANE_HELPERS:-16-19}                         # NOT the stage's 12-15: lane 3 owns E cores 12,13 (as the lanes calibration)
CAL=$AB/out/mini-lanes-aa-20261022
OUT=$AB/out/$STUDY; ROUNDS=${ROUNDS:-12}; MAXR=${MAXR:-24}
case $LANE in 1) CPUS=2,4; SIBS=3,5;; 2) CPUS=6,8; SIBS=7,9;; 3) CPUS=12,13; SIBS="";; esac
[ -n "${LANE_CPUS:-}" ] && { CPUS=$LANE_CPUS; SIBS=${LANE_SIBS:-}; }   # test hook only (laptop dry tests); unset on mini
TEMPZ=; for z in /sys/class/thermal/thermal_zone*; do [ "$(cat "$z/type" 2>/dev/null)" = x86_pkg_temp ] && TEMPZ=$z; done
lpy() { python3 -I "$LH/lane_check.py" "$@"; }
tnow() { date +%s.%N; }
temp() { echo $(( $(cat "$TEMPZ/temp" 2>/dev/null || echo 0) / 1000 )); }
thr() { local s=0 c v; for c in ${1//,/ }; do v=$(cat /sys/devices/system/cpu/cpu$c/thermal_throttle/core_throttle_total_time_ms 2>/dev/null || echo 0); s=$((s + ${v:-0})); done; echo $s; }
lnote() { # lnote TEXT: one line to driver.log when the text changes, else at most every 20 min
  if [ "${LN_TXT:-}" != "$1" ] || [ $((SECONDS - ${LN_T:-0})) -ge 1200 ]; then echo "$(date -Is) $1" >> "$OUT/driver.log"; LN_TXT=$1; LN_T=$SECONDS; fi; }
stop_requested() { [ -e "$OUT/abort" ] || [ -e "$AB/conf/skip-$TAG" ] || deadline_passed; }
ensure_sampler() { # the noise sampler (ab.py --noise needs samples; quiet_gate.py needs a recent one). One at a time (flock); the stage's own start_sampler reuses a live one.
  sampler_alive && return 0
  exec 8> "$AB/scratch/sampler.lock"; flock -w 60 8 || true
  sampler_alive || start_sampler 8>&-
  flock -u 8; exec 8>&-
}
lane_wait() { # lane_wait PEND STOPCHK: block until a run (PEND=1: also no stage waits for its alone gate) or a process (PEND=0) may start on this lane. Return 1 when a stop is requested (STOPCHK=1).
  local why
  while :; do
    [ "${2:-1}" = 1 ] && stop_requested && return 1
    if [ "$1" = 1 ] && why=$(lpy pending); then lnote "yield: stage $why waits for its alone gate (a lane run now would hold its load check back)"
    elif why=$(lpy conflict --cpus "$CPUS" --sibs "$SIBS" --self "${LANE_DRIVER_PID:-$$}"); then lnote "blocked: $why"
    else return 0; fi
    sleep 15
  done
}
gate_process() { # before every timed process (inside run_one): sampler alive, lane free, quiet window (the thermal cool-down gate is off: lanes run together)
  ensure_sampler; lane_wait 0 0
  python3 -I "$AB/tools/quiet_gate.py" ${LANE_QUIET_ARGS:-30 900} || echo "$(date +%T) quiet gate timed out" >&2
}
nostart() { # nostart REASON: marker NOSTART (reason + the calibration's lane lines), status line, exit; the EXIT trap then writes no DONE
  { echo "$1"; date -Is; grep -a -E '^ +t3-l[123]: |RESULT \(total\)' "$CAL/score-on-mini.txt" 2>/dev/null; } > "$OUT/NOSTART"
  say "$TAG NOSTART: $1"; echo "$(date -Is) NOSTART: $1" >> "$OUT/driver.log"; NOSTART=1; exit 0
}
lane_finish() { # EXIT trap: the noise slice for the fetch, the final analysis, DONE (content rc=N date + the reason), also after a crash
  local rc=$?; trap - EXIT
  [ -n "${NOSTART:-}" ] && exit 0
  if [ -s "$OUT/t_start" ]; then
    python3 -I -c 'import sys,json; t0=float(open(sys.argv[2]).read())-60
for l in open(sys.argv[1]):
    try:
        if json.loads(l)["ts"]>=t0: print(l,end="")
    except Exception: pass' "$NOISE" "$OUT/t_start" > "$OUT/noise-slice.jsonl" 2>/dev/null
    lane_analyse
  fi
  echo "rc=$rc $(date -Is) ${END_NOTE:-ended}" > "$OUT/DONE"
  echo "$(date -Is) ALLDONE rc=$rc ${END_NOTE:-ended}" >> "$OUT/driver.log"
  say "$TAG finished rc=$rc (${END_NOTE:-ended}): $OUT/DONE written"
}
lane_begin() { # the start rule (README): wait for the calibration DONE, read its verdict, start only if this lane passed (and lane 1 did), then wait for a free lane and for no stage at its alone gate
  mkdir -p "$OUT" "$AB/scratch"; echo $$ > "$OUT/driver.pid"; export LANE_DRIVER_PID=$$
  trap lane_finish EXIT; trap 'END_NOTE="terminated by a signal"; exit 143' TERM INT HUP
  say "$TAG: waiting for $CAL/DONE (driver PID $$, lane $LANE on CPUs $CPUS); starts only if lane $LANE passed the calibration"
  while [ ! -s "$CAL/DONE" ]; do stop_requested && nostart "stopped (abort file, conf/skip-$TAG or deadline) before the calibration ended"; sleep 20; done
  local v rc; v=$(lpy verdict --lane "$LANE" --require-lane1 2>&1); rc=$?
  echo "$(date -Is) calibration verdict rc=$rc: $v" >> "$OUT/driver.log"
  [ $rc -eq 0 ] || nostart "$v (rc=$rc: 3 lane failed, 4 lane 1 failed, 5 no verdict)"
  say "$TAG: $v; waiting for a free lane and for the stage queue's alone gates"
  lane_wait 1 || nostart "stopped before the first run"
  date +%s.%N > "$OUT/t_start"; say "$TAG START: lane $LANE CPUs $CPUS siblings ${SIBS:-none}, helpers $AB_HELPERS, gate off, noise $NOISE, results $OUT"
}
lane_one() { # lane_one LABEL ARM K: one run -> $OUT/LABEL.K.txt and LABEL.K.meta (t0 t1 pkg_c throttle_ms cpus gate); skipped when done; STOP=1 when a stop is requested
  local lab=$1 arm=$2 k=$3 f=$OUT/$1.$3 t0 p0 m0 t1 m1
  [ -n "${STOP:-}" ] && return 1
  [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  lane_wait 1 || { STOP=1; return 1; }
  t0=$(tnow); p0=$(temp); m0=$(thr "$CPUS")
  CPUS=$CPUS "$RUN_ONE" "$arm" > "$f.txt"
  t1=$(tnow); m1=$(thr "$CPUS")
  if lpy conflict --cpus "$CPUS" --sibs "$SIBS" --self "$LANE_DRIVER_PID" --pinned-only > "$f.why" 2>&1; then   # something pinned itself onto the lane during the run: the run is not clean
    mv "$f.txt" "$f.txt.tainted"; echo "$(date +%T) $lab round $k TAINTED: $(cat "$f.why")" >> "$OUT/driver.log"; return 0; fi
  rm -f "$f.why"
  echo "{\"t0\": $t0, \"t1\": $t1, \"pkg_c\": $p0, \"throttle_ms\": $((m1 - m0)), \"cpus\": \"$CPUS\", \"gate\": 0}" > "$f.meta"
  echo "$(date +%T) $lab round $k done (pkg_c at start $p0, $(awk -v a="$t0" -v b="$t1" 'BEGIN{printf "%.0f", b-a}') s)" >> "$OUT/driver.log"
}
lane_analyse() { # to_jsonl.py, then tools/ab.py --noise (mini's noise log) per figure; on the helper cores, nice 19
  local j f
  nice -n 19 taskset -c "$AB_HELPERS" python3 -I "$H/to_jsonl.py" "$OUT"; : > "$OUT/ab.txt"
  for j in "$OUT"/fig-*.jsonl; do [ -e "$j" ] || continue; f=$(basename "$j" .jsonl)
    { echo "== $f"; nice -n 19 taskset -c "$AB_HELPERS" python3 -I "$AB/tools/ab.py" "$j" --noise "$NOISE" 2>&1; } >> "$OUT/ab.txt"; done
}
min_clean() { awk '/^==/{n++} /^clean pairs/{gsub(",","",$3); if (m=="" || $3+0<m) m=$3+0} END{print (n? (m==""?0:m) : 0)}' "$OUT/ab.txt"; }
lane_rounds() { # lane_rounds PAIRFN: rounds 0..ROUNDS, then two more at a time while ANY figure has fewer than 10 clean pairs, at most round MAXR (END_NOTE says why it stopped)
  local k mc
  for k in $(seq 0 "$ROUNDS"); do "$1" "$k"; [ -n "${STOP:-}" ] && { END_NOTE="stopped by abort/skip/deadline in round $k"; return 0; }
    [ "$k" = 0 ] && ! round0_ok && { END_NOTE="round 0 failed (no CHECK ok): see $OUT/*.0.txt"; return 2; }; done
  lane_analyse; k=$ROUNDS
  while [ "$k" -lt "$MAXR" ]; do mc=$(min_clean); [ "${mc:-0}" -ge 10 ] && break
    "$1" $((k + 1)); [ "$((k + 2))" -le "$MAXR" ] && "$1" $((k + 2)); k=$((k + 2)); [ -n "${STOP:-}" ] && { END_NOTE="stopped by abort/skip/deadline in round $k"; return 0; }; lane_analyse; done
  END_NOTE="completed rounds 0..$k, min clean pairs $(min_clean)"; return 0
}

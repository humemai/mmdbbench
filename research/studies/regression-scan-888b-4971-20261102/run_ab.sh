#!/usr/bin/env bash
# REMOVE WHEN: the 888b83c926..4971f09ce2 regressions are located and filed (README.md of this folder), or regression-watch is retired.
# SCAN study (laptop-night-queue-20261022, default script name so the queue line needs no SCRIPT): where did two upstream regressions enter 888b83c926..4971f09ce2? It runs the probes of the
# 4971f09ce2 sweep (sets.tsv: watch-vector JDK 25, minmaxsql JDK 25 and 21, same program, arguments, -Xmx/-m, image, cores and run1.sh) on the CI engine jars of the SHAs in shas.txt.
# Queue study: resumable (a finished run is skipped), deadline-aware (NIGHT_DEADLINE; exit 75 = paused, the next runner start resumes), exit 0 = ALLDONE, 1 = a pinned jar changed or a unit failed 3 times,
# 2 = library missing (no CI fetch, no local build: the scan uses only jars already held), 4 = 3 runs in a row without a figure line.
# Design: ROUND k (0 = warm-up, dropped by score_scan.py; WARMUP=0 skips it) x UNIT (a row of sets.tsv) = one run of EVERY SHA, the SHA order rotated per round (offset (RSTEP k) mod N, RSTEP 5, or 1 when 5 divides N; N = 16: 5 is
# coprime to 16, so 16 rounds would put every SHA first once). A unit holds the shared timed lock (night_take / night_release) for its whole 16 runs, about 4 to 5 min; night_arm_gate runs before every run
# (quiet flag, quiet_gate, 65 C gate, start temperature within 2 C of the unit's first run), as the A/B studies do. Rounds are the outer loop, so a stop leaves whole rounds of all three units.
# Env: OUT (default scan), ROUNDS (measured rounds after the warm-up, default 3; raising it later appends rounds), WARMUP (default 1), SETS=a,b (only these sets), JDKS_ONLY=21 (only units of these JDKs),
# SHAS_ONLY=a,b (only these sha10, dry runs), CORES (default 6-7; dry runs only), NIGHT_DRY=1 (no gates: dry runs, no timing claim), NIGHT_LOCK (dry runs: scratch lock),
# RW_RUN1=<run1.sh copy without the quiet-flag wait> (dry runs inside quiet_build).
set -u
H=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$H"); . "$R/laptop-night-queue-20261022/night_lib.sh"
SW=$R/regression-sweep-66e6cadca0-20261021; RUNNER=${RW_RUN1:-$SW/run1.sh}
CORES=${CORES:-6-7}; T0=${CORES%-*}; T1=${CORES#*-}; OUT=${OUT:-scan}; case $OUT in /*) ;; *) OUT=$H/$OUT;; esac; mkdir -p "$OUT"
ROUNDS=${ROUNDS:-3}; WARMUP=${WARMUP:-1}
export NIGHT_DEADLINE=${NIGHT_DEADLINE:-$(( $(date +%s) + 8 * 3600 ))}
touch "$H/STARTED"
libdir() { local d; for d in "$HOME/build-scratch/jars-$1/arcadedb-lib" "$HOME/build-scratch/tb-lib/$1/arcadedb-lib"; do [ -d "$d" ] && { echo "$d"; return 0; }; done; return 1; }
# shas.txt -> parallel arrays S10 / LIB in scan order; PIN = engine jar hashes
S10=(); LIB=(); PIN=""
while IFS=$'\t' read -r s f _; do
  case $s in ''|'#'*) continue;; esac
  if [ -n "${SHAS_ONLY:-}" ]; then case ",$SHAS_ONLY," in *",$s,"*) ;; *) continue;; esac; fi
  l=$(libdir "$s") || { echo "no library for $s (the scan does not fetch or build jars: run repros/fetch-jars.sh or a sweep's jars.sh first)"; exit 2; }
  e=$(ls "$l"/arcadedb-engine-*.jar | grep -vE 'sources|tests' | head -1); [ -n "$e" ] || { echo "no engine jar in $l"; exit 2; }
  st=$(unzip -p "$e" com/arcadedb/arcadedb.properties | grep -E '^buildNumber' || true)
  case "$st" in *"$f"*) ;; *) echo "engine jar of $s is stamped '$st', not $f: stop"; exit 2;; esac
  S10+=("$s"); LIB+=("$l"); PIN="$PIN$(sha256sum "$e" | cut -c1-64) $s
"
done < "$H/shas.txt"
NS=${#S10[@]}; [ "$NS" -ge 2 ] || { echo "fewer than 2 SHAs"; exit 2; }
RSTEP=5; [ $(( NS % 5 )) = 0 ] && RSTEP=1   # rotation step coprime to NS (5 SHAs with step 5 never rotate), so N rounds put every SHA first once
# pin: the engine jar hashes of the first start; a later start refuses a changed jar (a rebuilt tb-lib, a re-fetched CI jar)
if [ -n "${SHAS_ONLY:-}" ]; then PINF=$OUT/jars.sha; else PINF=$H/jars.sha; fi
if [ -s "$PINF" ]; then [ "$(cat "$PINF")" = "$(printf '%s' "$PIN")" ] || { echo "pinned jar changed since the first round: stop ($PINF)"; exit 1; }; else printf '%s' "$PIN" > "$PINF"; fi
printf 'scan of %s SHAs (shas.txt order), cores %s nice 0; %s; %s\nrounds %s (+ warm-up %s)\n' "$NS" "$CORES" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$ROUNDS" "$WARMUP" > "$OUT/arms.info"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
EMPTY=0
# one run: SHA index $1, round $2, position in the round $3. Skipped when finished. 1 = redo the unit (memory gate SKIPPED, crash, timeout, deadline);
# an exit-0 run without a figure line counts toward the empty-run guard (3 in a row: exit 4)
one() { local i=$1 k=$2 pos=$3 f=$O/${S10[$1]}.$2; [ -s "$f.txt" ] && [ -s "$f.meta" ] && return 0
  night_arm_gate || return 1
  local t0 p0 m0; t0=$(date +%s.%N); p0=$(night_temp_c || echo 0); m0=$(thr)
  ( export CORES NICE=0 XMX=$XMX MEM=$MEM TMO=$TMO GATE_WAIT=${GATE_WAIT:-1800}   # run1.sh's memory gate (MemAvailable - cap >= 8 GiB) waits GATE_WAIT s, default 60: three SKIPPED runs would end the study on a busy laptop
    # shellcheck disable=SC2086
    "$RUNNER" "$PROG" "${LIB[$i]}" "$JDK" "$f" $ARGS > /dev/null 2>&1 )
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 )), \"ncores\": 2, \"sha\": \"${S10[$i]}\", \"round\": $k, \"pos_in_round\": $pos}" > "$f.meta"
  if ! grep -q '^# exit 0' "$f.txt" 2>/dev/null; then rm -f "$f".txt "$f".meta "$f".raw "$f".stderr; return 1; fi
  if ! grep -qE "$OKRE" "$f.txt"; then EMPTY=$((EMPTY + 1)); rm -f "$f".meta; mv "$f.txt" "$f.empty.$EMPTY" 2> /dev/null
    [ "$EMPTY" -ge 3 ] && { echo "$(date +%T) $SET jdk$JDK: 3 runs in a row without a figure line ($OKRE): stop (empty-run guard)"; exit 4; }; return 1; fi
  EMPTY=0; return 0; }
# one UNIT (round K of the current set x JDK): every SHA once in the rotated order under one lock hold; a failed run ends the hold, the rest is redone (finished runs stay), 3 failed holds end the study
unit() { local k=$1 tries=0 i pos ok off
  while :; do
    night_take || { echo "$(date +%T) deadline: $SET jdk$JDK round $k not started"; exit 75; }
    ok=1; off=$(( (RSTEP * k) % NS ))
    for pos in $(seq 0 $((NS - 1))); do
      i=$(( (pos + off) % NS ))
      one "$i" "$k" "$pos" || { ok=0; break; }
    done
    night_release
    [ $ok = 1 ] && { echo "$(date +%T) $SET jdk$JDK round $k done"; return 0; }
    tries=$((tries + 1))
    [ "$tries" -ge 3 ] && { echo "$(date +%T) $SET jdk$JDK round $k failed 3 times: stop"; exit 1; }
    [ "$(night_now)" -ge $(( NIGHT_DEADLINE + 1800 )) ] && { echo "$(date +%T) round $k paused (deadline + 30 min)"; exit 75; }
    echo "$(date +%T) round $k: a run failed (try $tries), redo the rest in 60 s"; sleep 60
  done; }
# units = rows of sets.tsv
U_SET=(); U_JDK=(); U_PROG=(); U_ARGS=(); U_TMO=(); U_XMX=(); U_MEM=(); U_OKRE=()
while IFS=$'\t' read -r SET JDK PROGREL ARGS TMO XMX MEM OKRE _; do
  case $SET in ''|'#'*) continue;; esac
  if [ -n "${SETS:-}" ]; then case ",$SETS," in *",$SET,"*) ;; *) continue;; esac; fi
  if [ -n "${JDKS_ONLY:-}" ]; then case ",$JDKS_ONLY," in *",$JDK,"*) ;; *) continue;; esac; fi
  case $PROGREL in @/*) P=$H/${PROGREL#@/};; *) P=$R/$PROGREL;; esac
  [ -f "$P" ] || { echo "program $P missing"; exit 2; }
  U_SET+=("$SET"); U_JDK+=("$JDK"); U_PROG+=("$P"); U_ARGS+=("$ARGS"); U_TMO+=("$TMO"); U_XMX+=("$XMX"); U_MEM+=("$MEM"); U_OKRE+=("$OKRE")
done < "$H/sets.tsv"
[ "${#U_SET[@]}" -ge 1 ] || { echo "no unit selected"; exit 2; }
K0=1; [ "$WARMUP" = 1 ] && K0=0
for k in $(seq "$K0" "$ROUNDS"); do
  for u in "${!U_SET[@]}"; do
    SET=${U_SET[$u]}; JDK=${U_JDK[$u]}; PROG=${U_PROG[$u]}; ARGS=${U_ARGS[$u]}; TMO=${U_TMO[$u]}; XMX=${U_XMX[$u]}; MEM=${U_MEM[$u]}; OKRE=${U_OKRE[$u]}
    O=$OUT/$SET-jdk$JDK; mkdir -p "$O"; unit "$k"
  done
done
python3 "$H/score_scan.py" "$H" "$OUT" && echo ALLDONE

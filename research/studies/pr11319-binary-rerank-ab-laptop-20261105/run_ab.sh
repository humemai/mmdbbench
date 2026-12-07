#!/usr/bin/env bash
# run_ab.sh: the TIMED script of the pr11319 study (README.md of this folder; laptop night queue entry, runs without arguments; env OUT=ab names the run, CELL the cell). Copy of the timed mode of
# vector-quant-screen-20261025/java-layer/run_ab_jvgap.sh (rounds, ABBA rotation, lock, gates, ab.py --noise, stopping rule unchanged) with these differences and nothing else:
#  (1) arms differ by ENGINE JAR, not by name: <arm> = base engine, <arm>-head = PR head engine, <arm>-aa = base engine again (A/A); one classpath function (env.sh cp_for) swaps exactly one jar;
#  (2) identity: identity.sh check (engine and shared jars by sha256, class-list proof) and the object-header check, else REFUSED; the SHA256SUMS of the study scripts must hold (scripts unchanged since the dry run);
#  (3) the answer check (answer_check.sh) runs once before round 0 under the lock; a failure is INVALID (exit 1, nothing timed);
#  (4) pre-registered (ef, rerank) per arm from env.sh arm_set (no calibration read), and per-arm metrics (arm_metrics: ad-BINARY trio lat qps1 qpsN, the others lat);
#  (5) analysis by score.py (own converter, explicit pairs). Exit 0 = ALLDONE (score.md = the verdict), 75 = paused at NIGHT_DEADLINE (resumed next night; finished runs are skipped), 1 = refused or invalid.
# REMOVE WHEN: the verdict of PR 11319 is posted on ArcadeData/arcadedb#11319 and recorded in DECISIONS.md. Env: ARMS, METRICS (default per arm), NROUNDS (12), MAXR (20), MINCLEAN (10), CPUS (6,7), HEAP (5g), NQ (1000), JMH_EXTRA,
# PR_DRY=1 (dry run: no marker checks), NIGHT_DRY=1 (no gates, no claims).
set -u
RUN=${OUT:-ab}; H=$(cd "$(dirname "$0")" && pwd); CELL=${CELL:-dbpedia-openai3-1536-100000}
. "$H/env.sh" || exit 1; . "$REPROS/laptop-night-queue-20261022/night_lib.sh"
[ "$CELL" = dbpedia-openai3-1536-100000 ] || [ -n "${PR_DRY:-}" ] || { echo "REFUSED: cell $CELL is not pre-registered" >&2; exit 1; }
if [ -z "${PR_DRY:-}" ]; then
  [ -e "$H/prep-$CELL.OK" ] && [ -e "$H/dry.OK" ] || { echo "REFUSED: prep-$CELL.OK or dry.OK missing in $H (prep.sh and dry.sh must end ok first)" >&2; exit 1; }
  ( cd "$H" && sha256sum -c --quiet SHA256SUMS ) || { echo "REFUSED: a study script differs from SHA256SUMS (edited after pre-registration; a change is a new study)" >&2; exit 1; }
fi
HEAP=${HEAP:-5g}; NQ=${NQ:-1000}; CPUS=${CPUS:-6,7}; N=${NROUNDS:-12}; MAX=${MAXR:-20}; MINC=${MINCLEAN:-10}; T0=${CPUS%,*}; T1=${CPUS#*,}; NT=2
D=$DATA/$CELL; W=$WORK/$CELL; P=$OUT/$CELL; O=$P/$RUN; mkdir -p "$O"
ARMS=${ARMS:-"ad-BINARY ad-BINARY-head ad-BINARY-aa jv-BQ jv-BQ-head ad-NONE ad-NONE-head"}
JMH_EXTRA=${JMH_EXTRA:-"-f 1 -wi 3 -w 2s -i 5 -r 2s"}
for arm in $ARMS; do [ -e "$P/$(base_arm "$arm").done" ] || { echo "REFUSED: arm $arm not prepared (run prep.sh)" >&2; exit 1; }; arm_set "$arm" > /dev/null || { echo "REFUSED: no pre-registered setting for $arm" >&2; exit 1; }; done
IDL=$(bash "$H/identity.sh" check) || { echo "REFUSED: identity check failed" >&2; exit 1; }
CHF=$(taskset -c 14,15 java "${JFLAGS[@]}" -XX:+PrintFlagsFinal -version 2> /dev/null | grep -E 'UseCompactObjectHeaders' || true)
printf '%s\n' "$CHF" | grep -Eq 'UseCompactObjectHeaders[[:space:]]+=[[:space:]]+false' || { echo "REFUSED: UseCompactObjectHeaders is not false: '$CHF'" >&2; exit 1; }
{ echo "cell $CELL, run $RUN, cores $CPUS, heap $HEAP, JMH $JMH_EXTRA, nq $NQ; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"; cat "$H/MANIFEST-pr11319.txt"; cat "$H/MANIFEST-classes.txt" 2> /dev/null
  echo "$IDL"; echo "jvm default object headers: $CHF"
  for arm in $ARMS; do echo "arm $arm engine $(basename "$(arm_engine "$arm")") sha256 $(sha256sum < "$(arm_engine "$arm")" | cut -c1-16) ef,rerank = $(arm_set "$arm") metrics: $(arm_metrics "$arm")"; done; } > "$O/arms.txt"
# answer check, once, under the lock (before round 0): INVALID on any difference between the engines' answers
night_take || { echo "$(date +%T) deadline: answer check not started"; exit 75; }
CELL=$CELL CPUS=$CPUS HEAP=$HEAP NQ=$NQ bash "$H/answer_check.sh" "$O"; rc=$?
night_release
[ $rc -eq 0 ] || { echo "INVALID: the answer check failed (see $O/answer-check.FAIL); nothing timed" >&2; exit 1; }
echo "$(cat "$O/answer-check.OK")" >> "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
cur=; trap '[ -n "$cur" ] && kill "$cur" 2> /dev/null; exit 143' TERM INT
run1() { local arm=$1 metric=$2 k=$3 f=$O/$1.$2.$3 bm tu t b ef rr extra
  case " $(arm_metrics "$arm") " in *" $metric "*) ;; *) return 0;; esac
  [ -s "$f.json" ] && [ -s "$f.meta" ] && return 0
  b=$(base_arm "$arm"); read -r ef rr <<< "$(arm_set "$arm")"
  case $metric in lat) bm=sample; tu=us; t=1;; qps1) bm=thrpt; tu=s; t=1;; qpsN) bm=thrpt; tu=s; t=$NT;; *) echo "metric $metric" >&2; return 2;; esac
  extra="-p ef=$ef -p rerank=$rr -p nq=$NQ -bm $bm -tu $tu -t $t"
  night_arm_gate || return 1
  local t0 p0 m0 rc; t0=$(date +%s.%N); p0=${NIGHT_ARM_START_C:-0}; m0=$(thr)
  taskset -c "$CPUS" nice -n 10 java -Xmx$HEAP "${JFLAGS[@]}" -cp "$(cp_for "$(arm_engine "$arm")")" org.openjdk.jmh.Main QueryBench $JMH_EXTRA $extra -rf json -rff "$f.json" -p arm="$b" -p dir="$D" -p work="$W" \
    -jvmArgs "-Xmx$HEAP ${JFLAGS[*]}" > "$f.log" 2>&1 & cur=$!; wait $cur; rc=$?; cur=
  [ $rc -eq 0 ] && [ -s "$f.json" ] || { echo "$(date +%T) $arm $metric r$k FAILED rc=$rc (log $f.log)" >&2; rm -f "${f:?}.json"; return 2; }
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"; echo "$(date +%T) $arm $metric r$k done"; }
# order K: rotate the arm list by 5 per round, reverse it on odd rounds: every pair meets both orders over the rounds
order() { local k=$1 n i; local -a a=($ARMS); n=${#a[@]}; local -a o=(); for ((i = 0; i < n; i++)); do o+=("${a[$(( (i + k * 5) % n ))]}"); done
  if [ $((k % 2)) -eq 1 ]; then for ((i = n - 1; i >= 0; i--)); do echo "${o[$i]}"; done; else printf '%s\n' "${o[@]}"; fi; }
METRICS=${METRICS:-"lat qps1 qpsN"}
round() { local k=$1 metric arm rc; for metric in $METRICS; do
    night_take || { echo "$(date +%T) deadline: round $k $metric not started"; exit 75; }
    for arm in $(order "$k"); do run1 "$arm" "$metric" "$k"; rc=$?
      if [ $rc -eq 1 ]; then night_release; for f in "${O:?}"/*."${metric:?}.${k:?}".json "${O:?}"/*."${metric:?}.${k:?}".meta; do rm -f "$f"; done; echo "$(date +%T) round $k $metric dropped (deadline + 30 min)"; exit 75; fi
    done; night_release; done; }
analyse() { python3 -I "$H/score.py" "$O" --mincount; }
for k in $(seq 0 "$N"); do round "$k"; done
k=$((N + 1)); mc=$(analyse)
while [ "${mc:-0}" -lt "$MINC" ] && [ "$k" -le "$MAX" ]; do round "$k"; k=$((k + 1)); mc=$(analyse); done
python3 -I "$H/score.py" "$O"; src=$?; echo "MINCLEAN $mc"; echo "SCORE exit $src"; echo ALLDONE

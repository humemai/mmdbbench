#!/usr/bin/env bash
# run_ab_jvgap.sh time CELL: the TIMED mode of run_ab_java.sh, copied for the jvgap study (README "ArcadeDB vs raw jvector after #11006 and #11103"), with three differences and nothing else:
#  (1) A/A arms: an arm named <arm>-AA (ad-NONE-AA in the jvgap study) is the arm <arm> run again, under its own file prefix, with the SAME files, calibration and -p arm=<arm> (DECISIONS #240 point 1, arm Z = A again);
#      to_jsonl_java.py already pairs jv-FP32 with every other jv-* arm and ad-NONE with every other ad-* arm, so the A/A pairs need no converter change;
#  (2) identity: the jars of MJARS must match the sha256 lines of MANIFEST-jvgap-<sha10>.txt (sha256sum -c) and the JVM must run with default object headers (UseCompactObjectHeaders false), else REFUSED; both lines go to arms.txt;
#  (3) prep mode is refused (prep is run_ab_java.sh, called by prep_jvgap_cell.sh).
# Everything else (rounds, ABBA rotation, lock, gates, ab.py --noise, stopping rule) is run_ab_java.sh byte for byte. REMOVE WHEN: the jvgap timed lines are DONE in ../../../DECISIONS.md.
# REMOVE WHEN: the layer-1 timed stage is decided in ../../../DECISIONS.md (README "Layer 1" rule applied, or the stage cancelled). Built 2026-10-25; NOT RUN YET (only smoke.sh ran).
# run_ab_java.sh prep|time CELL: layer 1 (the Java engine layer) of the vector quantization study. Pattern of ../../jvector-call-laptop-20261022/run_ab.sh: JMH runs per round, night_lib.sh gates and the shared timed lock,
# arms rotated and reversed round by round (every pair meets both orders), cores 6,7, round 0 = the warm-up ab.py drops, then rounds until every figure has >= 10 clean pairs, tools/ab.py --noise.
#   prep CELL  UNTIMED, through quiet_build (cores 4,5,8-15, never 6,7): Layer1Main build + query for every arm: the database / graph files, recall@10 and recall@1 over the efSearch x rerank grid,
#              memory, disk, and the MATCHED-RECALL setting of each arm (RESULT phase=calib). Resumable (a done step is skipped). An arm whose calib says reached=false (recall@10 < 0.95 at every tested
#              setting) or that prints SKIP (jv-INT8) is not timed: nothing can be compared at matched recall (FORCE_UNMATCHED=1 times it at its best-recall setting anyway).
#              NEED_GB=8 JOB_MEM_GB=9 bash ../../../tools/quiet_build.sh bash $PWD/run_ab_java.sh prep sift128-100000
#   time CELL  TIMED. Per ROUND and METRIC one lock hold (night_take) in which every timed arm runs once as a fresh JMH JVM at its calibrated (ef, rerank): QueryBench -bm sample -t 1 (lat: p50/p95/p99),
#              -bm thrpt -t 1 (qps1), -bm thrpt -t NT (qpsN, NT = number of timed cores). METRICS="lat qps1 qpsN build ingest" (build / ingest = BuildBench, one build per run: minutes at 100k, off by default).
#              Exit 0 = ALLDONE (ab.txt = verdict blocks), 75 = paused at NIGHT_DEADLINE (resumed next night; finished runs are skipped), 1 = refused.
# L1MAIN=<sha10> = the MAIN variant (2026-10-28, README "Main variant"): the same layer on the jars of upstream main <sha10> (engine + jvector 4.0.2), own classes / out / work dirs, arms ad-NONE ad-INT8 ad-BINARY ad-PQ<dim/8> jv-FP32 jv-BQ jv-PQ<dim/8>, the pair jv-BQ vs ad-BINARY added (to_jsonl_java.py --main); q_time_main.sh, prep_main_cell.sh, dry_main.sh.
# L1LUCENE=1 = the separate Lucene variant (target-lucene, layer1-out-lucene, layer1-work-lucene; the default tree is symlinked in read-only). STUDY (2026-10-27, README "Lucene arms and build time study"; needs L1LUCENE=1 = the lucene classes, see q_time_lucene.sh / q_time_build.sh / prep_lucene_cell.sh): STUDY=lucene times jv-FP32, jv-PQ<dim/8>, jv-PQ<dim/4> and the Lucene arms
#   lu-FP32 lu-BBQ1 lu-BBQ2 lu-SQ8 (ABDIR ab-lucene; the jvector arms' prep is shared with the existing studies: a done step is skipped); STUDY=build times index BUILD and INGEST of EVERY arm (jv, ad, lu), ABDIR ab-build,
#   NROUNDS 7 (round 0 = warm-up, dropped), MAXR 11, MINCLEAN 7 (ab.py gives no verdict below 7 clean pairs; the campaign rule needs 3 / 5 / 10 by effect size, so 7 covers the first two and is extended to 10 for a small effect). BUILD_SET=core (STUDY=build only) = jv-FP32, jv-PQ<dim/8>, jv-PQ<dim/4>, ad-NONE and the lu arms instead of every arm. Both use their own output dir: nothing of the existing `ab` studies is touched. MINCLEAN env = clean pairs wanted (default 10).
# Pairs (A = baseline; ratio B/A > 1 = B worse for time, ab.py handles rate): jv-FP32 vs every jv arm; ad-NONE vs every ad arm; jv-FP32 vs ad-NONE (what the engine's integration costs without quantization);
#   lu-FP32 vs every lu arm; jv-FP32 vs lu-FP32 (harness check); jv-PQ<dim/8> vs lu-BBQ1 (the 32x bucket); jv-PQ<dim/4> vs lu-BBQ2 (the 16x bucket) [only where both arms are in the dir];
#   jv-PQ<S> vs ad-PQ<S> (the same quantizer inside and outside ArcadeDB). Env: ARMS, METRICS, NROUNDS (12), MAXR (20), CPUS (6,7), HEAP (4g), NQ (1000), JMH_EXTRA, NIGHT_DRY=1 (no gates, no claims), FORCE_UNMATCHED.
set -u
[ "${1:-}" = time ] || { echo "run_ab_jvgap.sh: time mode only (prep is run_ab_java.sh, called by prep_jvgap_cell.sh)" >&2; exit 4; }
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../../laptop-night-queue-20261022/night_lib.sh"
MODE=${1:?prep|time}; CELL=${2:?e.g. sift128-100000 or dbpedia-openai3-1536-100000}; D=$DATA/$CELL; W=$WORK/$CELL; P=$OUT/$CELL; mkdir -p "$W" "$P"
if [ -n "${L1LUCENE:-}" ]; then   # link step (2026-10-27): the prepared files of the default tree appear read-only (symlinks) in the Lucene variant's own dirs; nothing of layer1-out / layer1-work is written
  for _t in "" ${L1AD:+-lucene}; do   # L1AD (2026-10-29): the lucene tree is a second source (its lu-* done markers and logs are the gate of the build study), and ad-* (jv-* too while the jvector jar is main's 4.0.2) of the 26.10.2 trees are linked ONLY as done markers/logs of the build study (it builds its own databases), never their databases
    BO=$SCR/layer1-out$_t/$CELL; BW=$SCR/layer1-work$_t/$CELL
    for f in "$BO"/*.done "$BO"/*.build.log "$BO"/*.query.log; do b=$(basename "$f"); if l1_adskip "$b" && [ "${STUDY:-}" != build ]; then continue; fi; [ -e "$f" ] && [ ! -e "$P/$b" ] && [ ! -L "$P/$b" ] && ln -s "$f" "$P/$b"; done
    for f in "$BW"/*; do b=$(basename "$f"); case $b in bb-*|lu-*) continue;; esac; l1_adskip "$b" && continue; [ -e "$f" ] && [ ! -e "$W/$b" ] && [ ! -L "$W/$b" ] && ln -s "$f" "$W/$b"; done
  done
fi
HEAP=${HEAP:-4g}; NQ=${NQ:-1000}; CPUS=${CPUS:-6,7}; STUDY=${STUDY:-}; bs() { [ "$STUDY" = build ]; }; N=${NROUNDS:-$(bs && echo 7 || echo 12)}; MAX=${MAXR:-$(bs && echo 11 || echo 20)}; MINC=${MINCLEAN:-$(bs && echo 7 || echo 10)}; T0=${CPUS%,*}; T1=${CPUS#*,}; NT=2
DIM=$(sed -E 's/.*"dim": *([0-9]+).*/\1/' "$D/meta.json"); case $STUDY in
  "") DEFARMS=;; lucene) DEFARMS="jv-FP32 jv-PQ$((DIM / 8)) jv-PQ$((DIM / 4)) $(l1_java vq.Layer1Main list --dim "$DIM" --set lucene | tr '\n' ' ')";;
  build) if [ "${BUILD_SET:-all}" = core ]; then DEFARMS="jv-FP32 jv-PQ$((DIM / 8)) jv-PQ$((DIM / 4)) ad-NONE $(l1_java vq.Layer1Main list --dim "$DIM" --set lucene | tr '\n' ' ')"
    else DEFARMS="$(l1_java vq.Layer1Main list --dim "$DIM" | tr '\n' ' ') $(l1_java vq.Layer1Main list --dim "$DIM" --set lucene | tr '\n' ' ')"; fi;; *) echo "STUDY=$STUDY (lucene|build)" >&2; exit 4;;
esac
[ -z "$STUDY" ] || [ -n "${L1LUCENE:-}" ] || { echo "STUDY=$STUDY needs L1LUCENE=1 (the classes with the lu arms)" >&2; exit 4; }
[ -z "${L1MAIN:-}" ] || [ -n "$STUDY" ] || DEFARMS="ad-NONE ad-INT8 ad-BINARY ad-PQ$((DIM / 8)) jv-FP32 jv-BQ jv-PQ$((DIM / 8))"   # main variant (README "Main variant"): the arms of its question, ARMS overrides
ARMS=${ARMS:-${DEFARMS:-$([ -n "$L1JVECTOR" ] && echo "jv-FP32 jv-INT8" || l1_java vq.Layer1Main list --dim "$DIM" | tr '\n' ' ')}}
[ -e "$CLS/vq/Layer1Main.class" ] || { echo "run build.sh first (L1JVECTOR=int8: build-int8-layer.sh): $CLS" >&2; exit 4; }
[ "$L1JVECTOR" != int8 ] || [ -f "${INT8_JAR:-}" ] || { echo "no #709 jar (run build-jvector-int8.sh first): ${INT8_JAR:-}" >&2; exit 4; }

if [ "$MODE" = prep ]; then
  for arm in $ARMS; do
    [ -e "$P/$arm.done" ] && { echo "skip $arm (done)"; continue; }
    echo "$(date +%T) prep $arm"
    l1_java -Xmx$HEAP vq.Layer1Main build --arm "$arm" --dir "$D" --work "$W" --nq "$NQ" > "$P/$arm.build.log" 2>&1
    l1_java -Xmx$HEAP vq.Layer1Main query --arm "$arm" --dir "$D" --work "$W" --nq "$NQ" > "$P/$arm.query.log" 2>&1
    if grep -q '^SKIP' "$P/$arm.query.log" || { grep -q 'BUILD ok' "$P/$arm.build.log" && grep -q 'QUERY ok' "$P/$arm.query.log"; }; then
      touch "$P/$arm.done"; echo "$(date +%T) ok $arm calib: $(l1_calib "$P/$arm.query.log") reached=$(l1_reached "$P/$arm.query.log")"
    else echo "FAILED $arm (logs in $P)" >&2; fi
  done
  grep -h '^RESULT {' "$P"/*.log | sed 's/^RESULT //' > "$P/results${L1LUCENE:+-lu}.jsonl"; echo "ALLDONE prep $CELL"; exit 0
fi

# ---- timed
METRICS=${METRICS:-$(bs && echo "build ingest" || echo "lat qps1 qpsN")}; JMH_EXTRA=${JMH_EXTRA:-"-f 1 -wi 3 -w 2s -i 5 -r 2s"}; O=$P/${ABDIR:-$([ -n "$STUDY" ] && echo "ab-$STUDY" || echo ab)}; mkdir -p "$O"; TIMED=
for arm in $ARMS; do
  b=${arm%-AA}
  [ -e "$P/$b.done" ] || { echo "arm $arm not prepared (run prep): skipped" >&2; continue; }
  grep -q '^SKIP' "$P/$b.query.log" && continue
  [ "$(l1_reached "$P/$b.query.log")" = true ] || [ -n "${FORCE_UNMATCHED:-}" ] || { echo "arm $arm never reached recall@10 0.95 (unmatched): not timed" >&2; continue; }
  TIMED="$TIMED $arm"
done
[ -n "${TIMED// /}" ] || { echo "REFUSED: no arm of $CELL is prepared and matched (run prep first); nothing to time" >&2; exit 1; }   # 2026-10-25: an unprepared cell went on to round 0
# identity (DECISIONS #240 point 1): the jars on the classpath are the ones MANIFEST-jvgap pins, and the JVM runs with default object headers (as every earlier cell of this screen did)
MJ=$JL/MANIFEST-jvgap-$L1MAIN.txt; [ -s "$MJ" ] || { echo "REFUSED: no $MJ" >&2; exit 1; }
( cd "$MJARS" && grep -E '^[0-9a-f]{64}  .*\.jar$' "$MJ" | sha256sum -c --quiet - ) || { echo "REFUSED: the jars in $MJARS differ from $MJ" >&2; exit 1; }
CHF=$(taskset -c 14,15 java "${JFLAGS[@]}" -XX:+PrintFlagsFinal -version 2> /dev/null | grep -E 'UseCompactObjectHeaders' || true)
printf '%s\n' "$CHF" | grep -Eq 'UseCompactObjectHeaders[[:space:]]+=[[:space:]]+false' || { echo "REFUSED: UseCompactObjectHeaders is not false: '$CHF'" >&2; exit 1; }
{ echo "cell $CELL, cores $CPUS, heap $HEAP, JMH $JMH_EXTRA, metrics $METRICS, nq $NQ; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"; cat "$JL/$MANIFEST"; cat "$MJ"; echo "identity: jars sha256 verified against $(basename "$MJ") (sha256sum -c ok)"; echo "jvm default object headers: $CHF"; l1_adinfo
  for arm in $TIMED; do echo "calib $arm ef,rerank = $(l1_calib "$P/${arm%-AA}.query.log")$([ "$arm" != "${arm%-AA}" ] && echo " (A/A: ${arm%-AA} again, same files and calibration)")"; done; } > "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
cur=; trap '[ -n "$cur" ] && kill "$cur" 2> /dev/null; exit 143' TERM INT
run1() { local arm=$1 metric=$2 k=$3 f=$O/$1.$2.$3 bm tu t cls=QueryBench ef rr extra="" jm=""; [ -s "$f.json" ] && [ -s "$f.meta" ] && return 0
  case $metric in lat) bm=sample; tu=us; t=1;; qps1) bm=thrpt; tu=s; t=1;; qpsN) bm=thrpt; tu=s; t=$NT;; build|ingest) cls=BuildBench;; *) echo "metric $metric" >&2; return 2;; esac
  if [ $cls = QueryBench ]; then read -r ef rr <<< "$(l1_calib "$P/${arm%-AA}.query.log")"; extra="-p ef=$ef -p rerank=$rr -p nq=$NQ -bm $bm -tu $tu -t $t"; jm=$JMH_EXTRA
  else case $arm in jv-*|lu-*) [ $metric = ingest ] && return 0;; esac; extra="-p phase=$([ $metric = ingest ] && echo ingest || echo index) -f 1 -wi 0 -i 1"; fi
  night_arm_gate || return 1
  local t0 p0 m0 rc; t0=$(date +%s.%N); p0=${NIGHT_ARM_START_C:-0}; m0=$(thr)
  taskset -c "$CPUS" nice -n 10 java -Xmx$HEAP "${JFLAGS[@]}" -cp "$(l1_cp)" org.openjdk.jmh.Main $cls $jm $extra -rf json -rff "$f.json" -p arm="${arm%-AA}" -p dir="$D" -p work="$W" \
    -jvmArgs "-Xmx$HEAP ${JFLAGS[*]}" > "$f.log" 2>&1 & cur=$!; wait $cur; rc=$?; cur=
  [ $rc -eq 0 ] && [ -s "$f.json" ] || { echo "$(date +%T) $arm $metric r$k FAILED rc=$rc (log $f.log)" >&2; rm -f "${f:?}.json"; return 2; }
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"; echo "$(date +%T) $arm $metric r$k done"; }
# order K: rotate the arm list by 5 per round, reverse it on odd rounds: every pair meets both orders over the rounds
order() { local k=$1 n i; local -a a=($TIMED); n=${#a[@]}; local -a o=(); for ((i = 0; i < n; i++)); do o+=("${a[$(( (i + k * 5) % n ))]}"); done
  if [ $((k % 2)) -eq 1 ]; then for ((i = n - 1; i >= 0; i--)); do echo "${o[$i]}"; done; else printf '%s\n' "${o[@]}"; fi; }
round() { local k=$1 metric arm rc; for metric in $METRICS; do
    night_take || { echo "$(date +%T) deadline: round $k $metric not started"; exit 75; }
    for arm in $(order "$k"); do run1 "$arm" "$metric" "$k"; rc=$?
      if [ $rc -eq 1 ]; then night_release; for f in "${O:?}"/*."${metric:?}.${k:?}".json "${O:?}"/*."${metric:?}.${k:?}".meta; do rm -f "$f"; done; echo "$(date +%T) round $k $metric dropped (deadline + 30 min)"; exit 75; fi
    done; night_release; done; }
analyse() { python3 -I "$H/to_jsonl_java.py" "$O" --clean --dim "$DIM" ${STUDY:+--extra} ${L1MAIN:+--main} > "$O/ab.txt"; sed -n 's/^MINCLEAN //p' "$O/ab.txt"; }
for k in $(seq 0 "$N"); do round "$k"; done
k=$((N + 1)); mc=$(analyse)
while [ "${mc:-0}" -lt "$MINC" ] && [ "$k" -le "$MAX" ]; do round "$k"; k=$((k + 1)); mc=$(analyse); done
analyse > /dev/null; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt" | head -120; echo "MINCLEAN $mc"; echo ALLDONE

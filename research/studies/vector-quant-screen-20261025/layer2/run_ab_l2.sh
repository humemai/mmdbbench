#!/usr/bin/env bash
# REMOVE WHEN: the layer-2 timed stage is decided in ../../../DECISIONS.md (README "Layer 2 rule" applied, or the stage cancelled). Built 2026-10-26 (a NIGHT_DRY plumbing run passed); QUEUED 2026-10-27 for the two decision cells (queue.txt OUT=l2-dbpedia-100k, l2-sift128-100k).
# run_ab_l2.sh time CELL: layer 2 (Python/SQL user layer: native wheel `arcadedb` vs JVM wheel `arcadedb-jvm`) timed stage of the vector quantization study. Pattern of ../java-layer/run_ab_java.sh: one fresh process per run,
# night_lib.sh gates and the shared timed lock, arms rotated and reversed round by round (every pair meets both orders), cores 6,7, round 0 = the warm-up ab.py drops, then rounds until every figure has >= 10 clean pairs, tools/ab.py --noise.
# Needs the untimed prep first (start_prep.sh, KEEP_DB=1: the databases under $WORK/CELL/<kind>-<arm> and results/prep/results.jsonl). The matched-recall setting (ef, rerank) of each arm comes from score_l2.py --calib; an arm that never
# reached recall@10 0.95 is not timed (FORCE_UNMATCHED=1 times it at its best-recall setting anyway). Per ROUND and METRIC one lock hold (night_take) in which every timed arm runs once as a fresh l2_time.py process:
# lat (1 thread: lat50/lat95/lat99/qps1) and qpsN (NT = 2 threads). Exit 0 = ALLDONE (ab.txt = verdict blocks), 75 = paused at NIGHT_DEADLINE (resumed next night; finished runs are skipped), 1 = refused.
# Pairs: <wheel>-NONE vs every other arm of that wheel; native-<arm> vs jvm-<arm> (engines differ); A/A control (DECISIONS #240 point 1, added 2026-11-06 before the first timed run): arm Z = <wheel>-NONE again under the id <wheel>Z-NONE (same database, same setting), paired against <wheel>-NONE; NO_Z=1 drops the Z arms (plumbing only). Env: ARMS ("native-NONE jvm-PQ8 ..."), METRICS ("lat qpsN"), NROUNDS (12), MAXR (20), CPUS (6,7), NQ (1000), PASSES (3), HEAP (JVM -Xmx, by dim), NIGHT_DRY=1 (no gates, no claims).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; . "$H/../../laptop-night-queue-20261022/night_lib.sh"
[ "${1:-}" = time ] && shift
CELL=${1:?e.g. sift128-100000 or dbpedia-openai3-1536-100000}; D=$DATA/$CELL; W=$WORK/$CELL; P=$OUT/timed/$CELL; mkdir -p "$P"
NQ=${NQ:-1000}; PASSES=${PASSES:-3}; CPUS=${CPUS:-6,7}; N=${NROUNDS:-12}; MAX=${MAXR:-20}; T0=${CPUS%,*}; T1=${CPUS#*,}; NT=2
DIM=$(l2_dim "$CELL"); HEAP=${HEAP:-2g}; [ -z "${HEAP_SET:-}" ] && [ "$DIM" -ge 768 ] && HEAP=${HEAP/2g/4g}
CAL=$P/calib.tsv; python3 -I "$H/score_l2.py" "$H/results/prep/results.jsonl" --calib "$CAL" > /dev/null || { echo "no prep results (run start_prep.sh)" >&2; exit 4; }
cal() { awk -F'\t' -v c="$CELL" -v k="$1" -v a="$2" '$1==k && $2==c && $3==a {print $4, $5, $7}' "$CAL"; }   # ef rerank reached
ARMS=${ARMS:-$(awk -F'\t' -v c="$CELL" '$2==c {print $1"-"$3}' "$CAL" | sort | tr '\n' ' ')}
METRICS=${METRICS:-"lat qpsN"}; O=$P/ab; mkdir -p "$O"; TIMED=
for id in $ARMS; do
  kind=${id%%-*}; arm=${id#*-}; bk=${kind%Z}; read -r ef rr ok <<< "$(cal "$bk" "$arm")"
  [ -d "$W/$bk-$arm" ] || { echo "arm $id: no database $W/$kind-$arm (prep with KEEP_DB=1): skipped" >&2; continue; }
  [ "${ok:-False}" = True ] || [ -n "${FORCE_UNMATCHED:-}" ] || { echo "arm $id never reached recall@10 0.95 (unmatched): not timed" >&2; continue; }
  TIMED="$TIMED $id"
done
if [ -z "${NO_Z:-}" ]; then for id in $TIMED; do case ${id%%-*} in *Z) continue;; esac; case $id in *-NONE) zid=${id%%-*}Z-NONE; case " $TIMED " in *" $zid "*) ;; *) TIMED="$TIMED $zid";; esac;; esac; done; fi
[ -n "${TIMED// /}" ] || { echo "REFUSED: no arm of $CELL is prepared and matched (run start_prep.sh first); nothing to time" >&2; exit 1; }
{ echo "cell $CELL, cores $CPUS, JVM heap $HEAP, NQ $NQ x $PASSES passes, NT $NT, metrics $METRICS; $(uname -r); $(grep -m1 'model name' /proc/cpuinfo)"
  for k in native jvm; do echo "wheel $k: $(sha256sum "$H"/wheels/$k/*.whl)"; done
  for id in $TIMED; do bk=${id%%-*}; bk=${bk%Z}; echo "calib $id ef,rerank,reached = $(cal "$bk" "${id#*-}")"; done; } > "$O/arms.txt"
thr() { echo $(( $(cat /sys/devices/system/cpu/cpu$T0/thermal_throttle/core_throttle_total_time_ms) + $(cat /sys/devices/system/cpu/cpu$T1/thermal_throttle/core_throttle_total_time_ms) )); }
cur=; trap '[ -n "$cur" ] && kill "$cur" 2> /dev/null; exit 143' TERM INT
run1() { local id=$1 metric=$2 k=$3 f=$O/$1.$2.$3 kind arm ef rr ok bk; [ -s "$f.json" ] && [ -s "$f.meta" ] && return 0
  kind=${id%%-*}; arm=${id#*-}; bk=${kind%Z}; read -r ef rr ok <<< "$(cal "$bk" "$arm")"
  night_arm_gate || return 1
  local t0 p0 m0 rc; t0=$(date +%s.%N); p0=${NIGHT_ARM_START_C:-0}; m0=$(thr)
  taskset -c "$CPUS" nice -n 10 env BENCH_HEAP=$HEAP NQ=$NQ PASSES=$PASSES NT=$NT "$SC/venv-l2-$bk/bin/python" "$H/l2_time.py" "$metric" "$arm" "$D" "$W/$bk-$arm" "$ef" "$rr" "$f.json" > "$f.log" 2>&1 & cur=$!; wait $cur; rc=$?; cur=
  [ $rc -eq 0 ] && [ -s "$f.json" ] || { echo "$(date +%T) $id $metric r$k FAILED rc=$rc (log $f.log)" >&2; rm -f "${f:?}.json"; return 2; }
  echo "{\"t0\": $t0, \"t1\": $(date +%s.%N), \"pkg_c\": $p0, \"throttle_ms\": $(( $(thr) - m0 ))}" > "$f.meta"; echo "$(date +%T) $id $metric r$k done"; }
# order K: rotate the arm list by 5 per round, reverse it on odd rounds: every pair meets both orders over the rounds
order() { local k=$1 n i; local -a a=($TIMED); n=${#a[@]}; local -a o=(); for ((i = 0; i < n; i++)); do o+=("${a[$(( (i + k * 5) % n ))]}"); done
  if [ $((k % 2)) -eq 1 ]; then for ((i = n - 1; i >= 0; i--)); do echo "${o[$i]}"; done; else printf '%s\n' "${o[@]}"; fi; }
round() { local k=$1 metric arm rc; for metric in $METRICS; do
    night_take || { echo "$(date +%T) deadline: round $k $metric not started"; exit 75; }
    for arm in $(order "$k"); do run1 "$arm" "$metric" "$k"; rc=$?
      if [ $rc -eq 1 ]; then night_release; for f in "${O:?}"/*."${metric:?}.${k:?}".json "${O:?}"/*."${metric:?}.${k:?}".meta; do rm -f "$f"; done; echo "$(date +%T) round $k $metric dropped (deadline + 30 min)"; exit 75; fi
    done; night_release; done; }
analyse() { python3 -I "$H/to_jsonl_l2.py" "$O" --clean > "$O/ab.txt"; sed -n 's/^MINCLEAN //p' "$O/ab.txt"; }
for k in $(seq 0 "$N"); do round "$k"; done
k=$((N + 1)); mc=$(analyse)
while [ "${mc:-0}" -lt 10 ] && [ "$k" -le "$MAX" ]; do round "$k"; k=$((k + 1)); mc=$(analyse); done
analyse > /dev/null; grep -E "^==|clean pairs|VERDICT|median" "$O/ab.txt" | head -120; echo "MINCLEAN $mc"; echo ALLDONE

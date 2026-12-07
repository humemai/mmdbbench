#!/usr/bin/env bash
# smoke.sh: proves every arm of layer 1 produces its RESULT lines: Layer1Main build + query (recall, memory, disk, calibration) for each arm, then ONE short JMH QueryBench per arm at the calibrated
# setting, and a BuildBench for two arms. NOT a timing run: JMH here is 1 fork, 1 warm-up and 2 measured iterations of 1 s, 10k vectors, whatever cores quiet_build gives it (never 6,7).
#   NEED_GB=6 JOB_MEM_GB=7 bash ../../../tools/quiet_build.sh bash $PWD/smoke.sh      (env: CELL=sift128-10000 NQ=200 ARMS="..." HEAP=3g)
set -uo pipefail; . "$(dirname "$0")/env.sh"
CELL=${CELL:-sift128-10000}; NQ=${NQ:-200}; HEAP=${HEAP:-3g}; D=$DATA/$CELL; W=$WORK/smoke/$CELL; O=${SMOKE_OUT:-$OUT/smoke/$CELL}; mkdir -p "$W" "$O"
[ -e "$JL/target/classes/vq/Layer1Main.class" ] || { echo "run build.sh first" >&2; exit 4; }
DIM=$(sed -E 's/.*"dim": *([0-9]+).*/\1/' "$D/meta.json")
ARMS=${ARMS:-$(l1_java vq.Layer1Main list --dim "$DIM" | tr '\n' ' ')}
JMH="-f 1 -wi 1 -w 1s -i 2 -r 1s"; fail=0
for arm in $ARMS; do
  echo "$(date +%T) == $arm"
  l1_java -Xmx$HEAP vq.Layer1Main build --arm "$arm" --dir "$D" --work "$W" --nq "$NQ" > "$O/$arm.build.log" 2>&1; rcb=$?
  l1_java -Xmx$HEAP vq.Layer1Main query --arm "$arm" --dir "$D" --work "$W" --nq "$NQ" > "$O/$arm.query.log" 2>&1; rcq=$?
  if grep -q '^SKIP' "$O/$arm.build.log" "$O/$arm.query.log"; then echo "   SKIP: $(grep -h '^SKIP' "$O/$arm.query.log" | head -1 | cut -c1-160)"; continue; fi
  if [ $rcb -ne 0 ] || [ $rcq -ne 0 ] || ! grep -q 'BUILD ok' "$O/$arm.build.log" || ! grep -q 'QUERY ok' "$O/$arm.query.log"; then echo "   FAILED build rc=$rcb query rc=$rcq (logs in $O)"; fail=$((fail + 1)); continue; fi
  read -r EF RR <<< "$(l1_calib "$O/$arm.query.log")"
  echo "   calib ef=$EF rerank=$RR reached=$(l1_reached "$O/$arm.query.log") | $(grep -h '"phase":"calib"' "$O/$arm.query.log" | sed -E 's/.*("recall10":[0-9.]+,"recall1":[0-9.]+).*/\1/')"
  l1_java -Xmx$HEAP org.openjdk.jmh.Main QueryBench $JMH -t 2 -bm sample -tu us -rf json -rff "$O/$arm.jmh-q.json" -p arm="$arm" -p dir="$D" -p work="$W" -p ef="$EF" -p rerank="$RR" -p nq="$NQ" \
    -jvmArgs "-Xmx$HEAP ${JFLAGS[*]}" > "$O/$arm.jmh-q.log" 2>&1 || { echo "   FAILED jmh query (log $O/$arm.jmh-q.log)"; fail=$((fail + 1)); continue; }
  echo "   jmh sample t=2: $(python3 -I - "$O/$arm.jmh-q.json" <<'PY'
import json, sys
m = json.load(open(sys.argv[1]))[0]["primaryMetric"]; p = m["scorePercentiles"]
print("p50 %.1f p95 %.1f p99 %.1f us (mean %.1f)" % (p["50.0"], p["95.0"], p["99.0"], m["score"]))
PY
)"
done
for arm in jv-FP32 ad-NONE; do case " $ARMS " in *" $arm "*) ;; *) continue;; esac
  for ph in index $([ "$arm" = ad-NONE ] && echo ingest); do
    l1_java -Xmx$HEAP org.openjdk.jmh.Main BuildBench -f 1 -wi 0 -i 1 -rf json -rff "$O/$arm.jmh-b-$ph.json" -p arm="$arm" -p dir="$D" -p work="$W" -p phase="$ph" -jvmArgs "-Xmx$HEAP ${JFLAGS[*]}" > "$O/$arm.jmh-b-$ph.log" 2>&1 \
      && echo "$arm BuildBench $ph: $(python3 -I -c "import json,sys; m=json.load(open(sys.argv[1]))[0]['primaryMetric']; print('%.2f s' % m['score'])" "$O/$arm.jmh-b-$ph.json")" || { echo "$arm BuildBench $ph FAILED ($O/$arm.jmh-b-$ph.log)"; fail=$((fail + 1)); }
  done; done
grep -h '^RESULT {' "$O"/*.log | sed 's/^RESULT //' > "$O/results.jsonl"; wc -l "$O/results.jsonl"
echo "SMOKE done failures=$fail"; exit $fail

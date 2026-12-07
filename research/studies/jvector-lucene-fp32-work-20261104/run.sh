#!/usr/bin/env bash
# run.sh: per-query work probe, jv-FP32 vs lu-FP32 on the cell dbpedia-openai3-1536-100000 (README.md). UNTIMED lane (MEASURE 0): it reads the finished cell, builds nothing, writes only to out-<stamp>/ here.
# Phases, each its own JVM like a JMH fork: work (counts, recall, graph shape, CHECK lines), time x 4 paths x 2 rounds (indicative per-query time), micro (cost of one fp32 similarity computation).
# Exit 0 only when every CHECK line is printed and OK. Run it through the heavy lane (MEASURE-QUEUE line in README.md); never on cores 0-7.
set -u
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
V=${V:-$HERE/../vector-quant-screen-20261025}; JL=$V/java-layer; CELL=${CELL:-dbpedia-openai3-1536-100000}
export L1LUCENE=1
# shellcheck source=/dev/null
. "$JL/env.sh"                                                # the harness's own classpath (l1_cp), JVM flags (JFLAGS), JDKs, data/work/out dirs of the Lucene variant
set -eo pipefail
CPUS=${PROBE_CPUS:-8-15}; HEAP=${PROBE_HEAP:-3g}
[[ $CPUS =~ ^(8|9|1[0-5])([,-](8|9|1[0-5]))*$ ]] || { echo "PROBE_CPUS=$CPUS: only cores 8-15 are allowed here (0-3 are the user's, 6,7 the timed pair, 4,5 spare)" >&2; exit 4; }
D=$DATA/$CELL; W=$WORK/$CELL; ARMS=$OUT/$CELL/ab-lucene/arms.txt; RESULT=$V/lucene-verdict-20261104/result.txt
STAMP=$(date +%Y%m%d-%H%M%S); OUTD=${OUTD:-$HERE/out-$STAMP}; mkdir -p "$OUTD"; ALL=$OUTD/result.out; : > "$ALL"
for f in "$ARMS" "$RESULT" "$D/base.npy" "$D/q.npy" "$D/gt.npy" "$W/jv-FP32.vecgraph" "$W/lu-FP32/segments_1" "$CLS/vq/Arms.class" "$CLS/vq/LuArm.class"; do
  [ -e "$f" ] || { echo "missing input: $f" >&2; exit 4; }
done
rc=0
emit() { echo "$*" | tee -a "$ALL"; }
chk() { local name=$1 ok=$2; shift 2; if [ "$ok" = 1 ]; then emit "CHECK $name OK $*"; else emit "CHECK $name FAIL $*"; rc=3; fi; }

# ---- provenance: the jars on the classpath are the ones the timed cell recorded in arms.txt
sha() { sha256sum "$1" | cut -d' ' -f1; }
exp_jv=$(grep -E '^[0-9a-f]{64}  jvector-4\.0\.1\.jar$' "$ARMS" | cut -d' ' -f1 | head -1 || true)
exp_lu=$(grep -E '^[0-9a-f]{64}  .*lucene-core-10\.5\.2\.jar$' "$ARMS" | cut -d' ' -f1 | head -1 || true)
act_jv=$(sha "$WHEEL_JARS/jvector-4.0.1.jar"); act_lu=$(sha "$LUCENE_JAR")
[ -n "$exp_jv" ] && [ "$exp_jv" = "$act_jv" ] && chk jar_sha_jvector 1 "$act_jv" || chk jar_sha_jvector 0 "arms.txt '$exp_jv' on disk '$act_jv'"
[ -n "$exp_lu" ] && [ "$exp_lu" = "$act_lu" ] && chk jar_sha_lucene 1 "$act_lu" || chk jar_sha_lucene 0 "arms.txt '$exp_lu' on disk '$act_lu'"
{ echo "stamp $STAMP ($(date -Is))"; echo "kernel $(uname -r)"; java -version 2>&1 | head -1; echo "cpus $CPUS heap $HEAP"; echo "cell $CELL"; echo "arms.txt $ARMS"; echo "result.txt $RESULT"; echo "classpath $(l1_cp)"; } > "$OUTD/env.txt"

# ---- compile the probe against the harness classes with the harness's build JDK
mkdir -p "$OUTD/classes"
taskset -c "$CPUS" "$BUILD_JDK/bin/javac" -Xlint:all -Xlint:-options --add-modules jdk.incubator.vector -d "$OUTD/classes" -cp "$(l1_cp)" "$HERE/src/vqprobe/WorkProbe.java"
CP="$OUTD/classes:$(l1_cp)"
probe() { taskset -c "$CPUS" java -Xmx"$HEAP" "${JFLAGS[@]}" -cp "$CP" vqprobe.WorkProbe "$@"; }

# ---- phase work
emit "## work"
wrc=0
probe work --dir "$D" --work "$W" --result "$RESULT" --arms "$ARMS" --nq 1000 --out "$OUTD" 2> "$OUTD/work.err" | tee "$OUTD/work.out" | tee -a "$ALL" || wrc=${PIPESTATUS[0]}
[ "$wrc" -eq 0 ] || { emit "work phase exit $wrc (stderr in $OUTD/work.err)"; rc=3; }

# ---- phase time: one JVM per path and round; round 2 runs the paths in reverse order
emit "## time (indicative, laptop, not an ab.py figure)"
r=1
for order in "jv-cos lu-harness jv-dot lu-direct" "lu-direct jv-dot lu-harness jv-cos"; do
  for p in $order; do
    trc=0
    probe time --dir "$D" --work "$W" --arms "$ARMS" --nq 1000 --path "$p" --round "$r" 2>> "$OUTD/time.err" | tee -a "$OUTD/time.out" | tee -a "$ALL" || trc=${PIPESTATUS[0]}
    [ "$trc" -eq 0 ] || { emit "time path $p round $r exit $trc (stderr in $OUTD/time.err)"; rc=5; }
  done
  r=$((r + 1))
done

# ---- phase micro
emit "## micro (cost of one fp32 similarity computation)"
mrc=0
probe micro --dir "$D" --work "$W" 2> "$OUTD/micro.err" | tee "$OUTD/micro.out" | tee -a "$ALL" || mrc=${PIPESTATUS[0]}
[ "$mrc" -eq 0 ] || { emit "micro phase exit $mrc (stderr in $OUTD/micro.err)"; rc=5; }

# ---- derived lines (text arithmetic over the lines above; information, not a CHECK)
emit "## derived"
awk '
function val(s, key,   m) { if (match(s, key "=[0-9.]+")) { m = substr(s, RSTART + length(key) + 1, RLENGTH - length(key) - 1); return m + 0 } return "" }
/^WORK jv-FP32 similarity_computations/ { jvs = val($0, "mean") }
/^WORK lu-FP32 similarity_computations/ { lus = val($0, "mean") }
/^TIME path=jv-cos / { jt += val($0, "median_of_pass_means_us"); jn++ }
/^TIME path=lu-harness / { lt += val($0, "median_of_pass_means_us"); ln++ }
/^TIME path=jv-dot / { dt += val($0, "median_of_pass_means_us"); dn++ }
/^TIME path=lu-direct / { xt += val($0, "median_of_pass_means_us"); xn++ }
/^MICRO jvector COSINE random/ { jc = val($0, "ns_per_compare_median") }
/^MICRO jvector DOT_PRODUCT random/ { jd = val($0, "ns_per_compare_median") }
/^MICRO lucene .* score\(node\) random/ { ls = val($0, "ns_per_compare_median") }
/^MICRO lucene .* bulkScore\(32 nodes\) random/ { lb = val($0, "ns_per_compare_median") }
END {
  if (jn > 0 && ln > 0 && jvs != "" && lus != "") {
    jt /= jn; lt /= ln
    printf "DERIVED time per query (mean of rounds, median of pass means): jv-cos %.1f us, lu-harness %.1f us, ratio lu/jv %.3f\n", jt, lt, lt / jt
    if (dn > 0) printf "DERIVED jv-dot (same walk, DOT_PRODUCT) %.1f us, jv-dot / jv-cos %.3f\n", dt / dn, (dt / dn) / jt
    if (xn > 0) printf "DERIVED lu-direct (HnswGraphSearcher only, no IndexSearcher/query rewrite) %.1f us, lu-direct / lu-harness %.3f\n", xt / xn, (xt / xn) / lt
    printf "DERIVED us per similarity computation (whole query time / computations): jv %.4f, lu %.4f\n", jt / jvs, lt / lus
    if (jc != "") printf "DERIVED scoring share of query time (computations x random-node ns / time): jv %.1f%% (COSINE %s ns)\n", 100 * jvs * jc / 1000 / jt, jc
    if (jd != "") printf "DERIVED jv with DOT_PRODUCT would score at %s ns random: share %.1f%%\n", jd, 100 * jvs * jd / 1000 / jt
    if (ls != "") printf "DERIVED lu score(node) share %.1f%% (%s ns); with bulkScore %s ns: %.1f%%\n", 100 * lus * ls / 1000 / lt, ls, lb, 100 * lus * lb / 1000 / lt
  } else { print "DERIVED unavailable (a WORK, TIME or MICRO line is missing)" }
}' "$ALL" | tee -a "$ALL"

# ---- every CHECK of the work phase must be present and OK
for name in settings_found_jv-FP32 settings_found_lu-FP32 settings_agree_jv-FP32 settings_agree_lu-FP32 nq_matches_arms_txt jv_recall_matches_result_txt_3dp lu_recall_matches_result_txt_3dp \
    jv_probe_ids_equal_harness_searcher lu_probe_ids_equal_harness_searcher jv_counter_equals_visited_plus_entry lu_replay_visited_equals_query_visited lu_replay_counter_equals_visited lu_replay_ids_equal_query_ids; do
  if grep -q "^CHECK $name OK " "$OUTD/work.out"; then :; else emit "CHECK $name MISSING-OR-FAIL"; rc=3; fi
done
grep -q '^CHECKS total=' "$OUTD/work.out" || { emit "CHECKS summary line missing from work.out"; rc=3; }
emit "RUN exit $rc (0 = every CHECK present and OK); output in $OUTD"
exit $rc

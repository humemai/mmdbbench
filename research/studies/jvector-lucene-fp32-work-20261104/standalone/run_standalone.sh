#!/usr/bin/env bash
# run_standalone.sh: JvectorLuceneWork.java (no harness classes) on JDK 21 and JDK 25 in Temurin containers. UNTIMED lane (MEASURE line in README.md).
# Per JDK, each phase is its own JVM (like a JMH fork): build, work, time x 4 paths x 2 rounds (round 2 in reverse order), micro. Then DERIVED lines (awk over the lines above) and a CHECK presence test.
# Inputs: two .fvecs files (BASE, QUERY). If they are missing and our .npy copies exist, they are converted first (uv run --no-project --with numpy; writes 614 MB + 6 MB into $DATA_DIR).
# The jars come from the local Maven repository (M2), at the versions and sha256 below; nothing is downloaded. No symlinks are followed into the containers: every mount is a resolved real directory.
# SMOKE=1: first 2000 vectors, 50 queries, 1 warm and 1 measured pass (a correctness smoke of the program, not a measurement).
# Exit 0 only when, for every JDK, every phase exited 0 and every CHECK is present and OK. Cores 8-15 only.
set -u
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
set -eo pipefail
M2=${M2:-$HOME/.m2/repository}; JDKS=${JDKS:-"21 25"}; CPUS=${PROBE_CPUS:-8-15}; MEM=${PROBE_MEM:-7g}; HEAP=${PROBE_HEAP:-4g}
DATA_DIR=${DATA_DIR:-$HOME/build-scratch/jvector-lucene-fp32-standalone/data}
NPY_DIR=${NPY_DIR:-$HOME/build-scratch/vector-quant-screen/data/dbpedia-openai3-1536-100000}
BASE=${BASE:-$DATA_DIR/base.fvecs}; QUERY=${QUERY:-$DATA_DIR/query.fvecs}; EF=${EF:-50}
EXTRA=(); WARM=3; PASSES=7
if [ "${SMOKE:-}" = 1 ]; then EXTRA=(--n 2000 --nq 50); WARM=1; PASSES=1; fi
[[ $CPUS =~ ^(8|9|1[0-5])([,-](8|9|1[0-5]))*$ ]] || { echo "PROBE_CPUS=$CPUS: only cores 8-15 are allowed here" >&2; exit 4; }
command -v docker > /dev/null || { echo "docker not found" >&2; exit 4; }
JV=$M2/io/github/jbellis/jvector/4.0.1/jvector-4.0.1.jar; LU=$M2/org/apache/lucene/lucene-core/10.5.2/lucene-core-10.5.2.jar
JARS=("$JV" "$LU" "$M2/org/agrona/agrona/1.20.0/agrona-1.20.0.jar" "$M2/org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.jar" "$M2/org/apache/commons/commons-math3/3.6.1/commons-math3-3.6.1.jar" "$M2/org/yaml/snakeyaml/2.4/snakeyaml-2.4.jar")
# the sha256 of the two jars that the main probe (run.sh) verified against the timed cell's arms.txt
SHA_JV=1a3294c25654fa0bc257714c6a91abc56dbf9d7959541bb7219e5626920950de; SHA_LU=39210e1024da5c31d1ad7571d622ebb122a8c4e23ff42e9bc380124973d8c635
for j in "${JARS[@]}"; do [ -f "$j" ] || { echo "missing jar: $j (M2=$M2)" >&2; exit 4; }; done
[ "$(sha256sum "$JV" | cut -d' ' -f1)" = "$SHA_JV" ] || { echo "jvector jar sha256 differs from the pinned one" >&2; exit 4; }
[ "$(sha256sum "$LU" | cut -d' ' -f1)" = "$SHA_LU" ] || { echo "lucene-core jar sha256 differs from the pinned one" >&2; exit 4; }
if [ ! -f "$BASE" ] || [ ! -f "$QUERY" ]; then
  [ -f "$NPY_DIR/base.npy" ] && [ -f "$NPY_DIR/q.npy" ] || { echo "no fvecs ($BASE, $QUERY) and no npy copies in $NPY_DIR" >&2; exit 4; }
  mkdir -p "$DATA_DIR"
  uv run --no-project --with numpy python "$HERE/npy_to_fvecs.py" "$NPY_DIR/base.npy" "$BASE"
  uv run --no-project --with numpy python "$HERE/npy_to_fvecs.py" "$NPY_DIR/q.npy" "$QUERY"
fi
BASE=$(readlink -f "$BASE"); QUERY=$(readlink -f "$QUERY")
STAMP=$(date +%Y%m%d-%H%M%S); OUTD=${OUTD:-$HERE/out-$STAMP}; mkdir -p "$OUTD"; ALL=$OUTD/result.out; : > "$ALL"
rc=0
emit() { echo "$*" | tee -a "$ALL"; }
CP=""; mounts=(); declare -A seen=()
ro() { local p=$1; [ -n "${seen[$p]:-}" ] || { seen[$p]=1; mounts+=(-v "$p:$p:ro"); }; }
for j in "${JARS[@]}"; do r=$(readlink -f "$j"); CP="$CP${CP:+:}$r"; ro "$(dirname "$r")"; done
ro "$(dirname "$BASE")"; ro "$(dirname "$QUERY")"; ro "$HERE"
emit "## standalone run $STAMP; base $BASE ($(stat -c %s "$BASE") bytes), query $QUERY ($(stat -c %s "$QUERY") bytes), ef $EF, SMOKE=${SMOKE:-0}"
{ for j in "${JARS[@]}"; do sha256sum "$(readlink -f "$j")"; done; sha256sum "$HERE/JvectorLuceneWork.java" "$BASE" "$QUERY"; } > "$OUTD/env.txt"

for jdk in $JDKS; do
  IMAGE=eclipse-temurin:$jdk-jdk; JD=$OUTD/jdk$jdk; W=$JD/work; mkdir -p "$W"; jo=$JD/out; : > "$jo"
  dock() { docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus "$CPUS" --memory "$MEM" --memory-swap "$MEM" --network none --tmpfs /tmp:rw,size=256m -e HOME=/tmp \
    "${mounts[@]}" -v "$JD:$JD" -w "$JD" "$IMAGE" "$@"; }
  prog() { dock java -Xmx"$HEAP" --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "$CP" "$HERE/JvectorLuceneWork.java" "$BASE" "$QUERY" --ef "$EF" --work "$W" --warm "$WARM" --passes "$PASSES" "${EXTRA[@]}" "$@"; }
  echo "image $IMAGE $(docker image inspect --format '{{.Id}}' "$IMAGE")" >> "$OUTD/env.txt"
  emit "## JDK $jdk ($IMAGE)"
  for ph in build work micro; do
    emit "## phase $ph"; prc=0
    prog --phase "$ph" 2>> "$JD/$ph.err" | tee -a "$jo" | tee -a "$ALL" || prc=${PIPESTATUS[0]}
    [ "$prc" -eq 0 ] || { emit "phase $ph exit $prc (stderr in $JD/$ph.err)"; rc=3; }
    if [ "$ph" = build ] && [ "$prc" -ne 0 ]; then break; fi
  done
  emit "## time (indicative, laptop, JDK $jdk container, not an ab.py figure)"
  r=1
  for order in "jv-cos lu-searcher jv-dot lu-direct" "lu-direct jv-dot lu-searcher jv-cos"; do
    for p in $order; do
      trc=0
      prog --phase time --path "$p" 2>> "$JD/time.err" | grep -v '^INFO ' | sed "s/^TIME path=$p /TIME path=$p round=$r /" | tee -a "$jo" | tee -a "$ALL" || trc=${PIPESTATUS[0]}
      [ "$trc" -eq 0 ] || { emit "time path $p round $r exit $trc (stderr in $JD/time.err)"; rc=5; }
    done
    r=$((r + 1))
  done
  emit "## derived (JDK $jdk)"
  awk '
  function val(s, key,   m) { if (match(s, key "=[0-9.]+")) { m = substr(s, RSTART + length(key) + 1, RLENGTH - length(key) - 1); return m + 0 } return "" }
  /^WORK jvector similarity_computations/ { jvs = val($0, "mean") }
  /^WORK lucene similarity_computations/ { lus = val($0, "mean") }
  /^TIME path=jv-cos / { jt += val($0, "median_of_pass_means_us"); jn++ }
  /^TIME path=lu-searcher / { lt += val($0, "median_of_pass_means_us"); ln++ }
  /^TIME path=jv-dot / { dt += val($0, "median_of_pass_means_us"); dn++ }
  /^TIME path=lu-direct / { xt += val($0, "median_of_pass_means_us"); xn++ }
  /^MICRO jvector COSINE random/ { jc = val($0, "ns_per_compare_median") }
  /^MICRO lucene .* score\(node\) random/ { ls = val($0, "ns_per_compare_median") }
  /^MICRO lucene .* bulkScore\(32 nodes\) random/ { lb = val($0, "ns_per_compare_median") }
  END {
    if (jn > 0 && ln > 0 && jvs != "" && lus != "") {
      jt /= jn; lt /= ln
      printf "DERIVED time per query (mean of rounds, median of pass means): jv-cos %.1f us, lu-searcher %.1f us, ratio lu/jv %.3f\n", jt, lt, lt / jt
      if (dn > 0) printf "DERIVED jv-dot (same walk, DOT_PRODUCT) %.1f us, jv-dot / jv-cos %.3f\n", dt / dn, (dt / dn) / jt
      if (xn > 0) printf "DERIVED lu-direct (HnswGraphSearcher only) %.1f us, lu-direct / lu-searcher %.3f\n", xt / xn, (xt / xn) / lt
      printf "DERIVED us per similarity computation (whole query time / computations): jv %.4f, lu %.4f\n", jt / jvs, lt / lus
      if (jc != "" && ls != "" && lb != "") printf "DERIVED micro random: jvector COSINE %s ns, lucene score %s ns, lucene bulkScore %s ns, score/bulkScore %.2f\n", jc, ls, lb, ls / lb
    } else { print "DERIVED unavailable (a WORK, TIME or MICRO line is missing)" }
  }' "$jo" | tee -a "$ALL"
  for name in jvector_counter_equals_visited_plus_entry jvector_cosine_and_dot_walks_equal lucene_visited_equals_scorer_calls lucene_searcher_ids_equal_replay_ids recall_sane; do
    grep -q "^CHECK $name OK " "$jo" || { emit "CHECK $name MISSING-OR-FAIL (JDK $jdk)"; rc=3; }
  done
  grep -q '^CHECKS total=[0-9]* failed=0$' "$jo" || { emit "CHECKS summary line missing or failed (JDK $jdk)"; rc=3; }
  grep -q "^INFO .*java=${jdk}\\." "$jo" || { emit "INFO line does not say java=$jdk"; rc=3; }
  [ "$(grep -c '^TIME path=' "$jo")" -eq 8 ] || { emit "expected 8 TIME lines (4 paths x 2 rounds) for JDK $jdk"; rc=5; }
  grep -q '^INFO .*jvector=PanamaVectorizationProvider' "$jo" || { emit "jvector provider is not Panama (JDK $jdk)"; rc=3; }
  [ "$rc" -ne 0 ] || [ "${KEEP_WORK:-}" = 1 ] || rm -rf "$W"
done
emit "RUN exit $rc (0 = every phase ok and every CHECK present and OK, all JDKs); output in $OUTD"
exit $rc

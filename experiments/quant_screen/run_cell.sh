#!/usr/bin/env bash
# run_cell.sh LAYER DATASET ARM [REPS]: one cell of the quantization screen (humemai/mmdbbench#106), both replicas of the A/A arm, each a fresh build and a fresh query process.
#   LAYER    java        the Java layer: QuantScreen.java on the jars of the arcadedb-jvm wheel (the engine and the jvector jar it ships)
#            py-jvm      the Python layer on the JVM wheel (arcadedb-jvm), SQL
#            py-native   the Python layer on the native wheel (arcadedb), SQL
#   DATASET  sift128 | dbpedia768   (prepared by prep_data.py into $QS_DATA/<dataset>)
#   ARM      NONE | INT8 | BINARY | PQ<S>        ArcadeDB, in every layer
#            jv-FP32 | jv-PQ<S> | jv-BQ | jv-NVQ<S>   jvector directly, java layer only (NVQ and BQ have no SQL surface)
#   REPS     the replicas to run, default "a b"
# Env: QS_DATA (prepared datasets, default ./data), QS_OUT (results, default ./out), QS_WORK (databases and graph files, removed after each replica, default ./work),
#      QS_WHEEL (the wheel version, both wheels, required), QS_HEAP (-Xmx of the java layer and the JVM wheel, default 6g), QS_EFS, QS_RERANKS, QS_FAULT (see py_arm.py).
# Output: $QS_OUT/<layer>.<dataset>.<arm>.<rep>.{build,query}.{out,err}; report.py reads the .out files (the RESULT lines). Exit 0 only when every step printed its closing marker.
set -euo pipefail
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
LAYER=${1:?layer}; DS=${2:?dataset}; ARM=${3:?arm}; REPS=${4:-"a b"}
QS_DATA=${QS_DATA:-$PWD/data}; QS_OUT=${QS_OUT:-$PWD/out}; QS_WORK=${QS_WORK:-$PWD/work}; QS_HEAP=${QS_HEAP:-6g}
: "${QS_WHEEL:?QS_WHEEL (the wheel version) is required}"
D=$QS_DATA/$DS
[ -e "$D/meta.json" ] || { echo "no prepared dataset at $D (run prep_data.py)" >&2; exit 4; }
mkdir -p "$QS_OUT" "$QS_WORK"
UVRUN=(uv run --no-project --python 3.12 --with numpy)

# step TAG MARKER CMD...: stdout to TAG.out, stderr to TAG.err; the step counts only when the marker is in the stdout and the command exited 0
step() {
  local tag=$1 marker=$2; shift 2
  echo "$(date +%T) start $tag"
  if ! "$@" > "$QS_OUT/$tag.out" 2> "$QS_OUT/$tag.err"; then echo "FAILED $tag (exit status, see $QS_OUT/$tag.err)" >&2; tail -20 "$QS_OUT/$tag.err" >&2 || true; return 1; fi
  grep -q "^$marker" "$QS_OUT/$tag.out" || { echo "FAILED $tag (no '$marker' line)" >&2; tail -20 "$QS_OUT/$tag.err" >&2 || true; return 1; }
  echo "$(date +%T) ok $tag"
}

for REP in $REPS; do
  base=$LAYER.$DS.$ARM.$REP
  db=$QS_WORK/$base
  rm -rf "$db"
  case $LAYER in
    java)
      JARS=${QS_JARS:?QS_JARS (the jars dir of the arcadedb-jvm wheel) is required for the java layer}
      CLASSES=${QS_CLASSES:?QS_CLASSES (where compile_java.sh wrote the classes) is required for the java layer}
      CP="$CLASSES:$(ls "$JARS"/*.jar | grep -v 'arcadedb-python-bridge' | tr '\n' ':')"
      J=(java --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED "-Xmx$QS_HEAP" -cp "$CP" QuantScreen)
      if [[ $ARM == jv-* ]]; then
        step "$base.query" "JV ok" "${J[@]}" jvector --arm "${ARM#jv-}" --dir "$D" --work "$db" --rep "$REP"
      else
        step "$base.build" "BUILD ok" "${J[@]}" arcade-build --arm "$ARM" --dir "$D" --db "$db" --rep "$REP"
        step "$base.query" "QUERY ok" "${J[@]}" arcade-query --arm "$ARM" --dir "$D" --db "$db" --rep "$REP"
      fi
      ;;
    py-jvm | py-native)
      if [ "$LAYER" = py-jvm ]; then PKG="arcadedb-jvm==$QS_WHEEL"; else PKG="arcadedb==$QS_WHEEL"; fi
      step "$base.build" "BUILD ok" env BENCH_HEAP="$QS_HEAP" "${UVRUN[@]}" --with "$PKG" python -I "$HERE/py_arm.py" build "$ARM" "$D" "$db" --rep "$REP"
      step "$base.query" "QUERY ok" env BENCH_HEAP="$QS_HEAP" "${UVRUN[@]}" --with "$PKG" python -I "$HERE/py_arm.py" query "$ARM" "$D" "$db" --rep "$REP"
      ;;
    *) echo "unknown layer $LAYER" >&2; exit 2 ;;
  esac
  rm -rf "$db"
done
echo "CELL ok $LAYER $DS $ARM"

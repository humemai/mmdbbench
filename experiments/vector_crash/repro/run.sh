#!/usr/bin/env bash
# run.sh JDK...: compile repro/NullRowRepro.java with each JDK's javac against the engine jars of env.sh (fetch_jars.sh if they are missing) and run it. Output: $BASE/out/repro-jdk<JDK>.txt and stdout. One thread, no timing, never a result of the study.
set -uo pipefail
H=$(cd "$(dirname "$0")/.." && pwd); . "$H/env.sh"
[ -e "$ENGINE_JAR" ] || bash "$H/fetch_jars.sh" "$ENGINE_VERSION" "$JARS" || { echo "run.sh: no engine jars" >&2; exit 1; }
[ "$(sha256sum < "$ENGINE_JAR" | cut -d' ' -f1)" = "$ENGINE_JAR_SHA" ] || { echo "run.sh: engine jar sha256 differs: $ENGINE_JAR" >&2; exit 1; }
CP=$(cp_of); mkdir -p "$BASE/out"; rc=0
for v in ${@:-$JDKS}; do
  d=$(jdkdir "$v"); c="$BASE/repro-classes$v"; rm -rf "$c"; mkdir -p "$c"
  "$d/bin/javac" --add-modules jdk.incubator.vector -cp "$CP" -d "$c" "$H/repro/NullRowRepro.java" 2>&1 | grep -v -e '^Note:' -e incubating -e '^warning' -e '^[0-9]* warning'
  [ "${PIPESTATUS[0]}" = 0 ] || { echo "run.sh: javac failed for jdk $v" >&2; rc=1; continue; }
  out="$BASE/out/repro-jdk$v.txt"
  # shellcheck disable=SC2046,SC2086
  timeout 600 taskset -c "$CPUS" "$d/bin/java" $(jflags_of "$v" 1g) -cp "$CP:$c" NullRowRepro "$BASE/repro-db$v" > "$out" 2> "$BASE/out/repro-jdk$v.err" || { echo "run.sh: repro failed on jdk $v (rc $?); stderr tail follows" >&2; tail -n 20 "$BASE/out/repro-jdk$v.err" >&2; rc=1; }
  echo "== jdk $v"; cat "$out"
done
exit $rc

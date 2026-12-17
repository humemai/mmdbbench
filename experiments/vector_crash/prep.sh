#!/usr/bin/env bash
# prep.sh: UNTIMED. Checks the engine jar sha256 and the two JDK trees, compiles src/*.java with EACH JDK's javac into $BASE/classes<v>,
# builds the template databases (study A: one of A_N0 rows; study B: one per size) with JDK 25. Writes exactly one of $BASE/markers/prep.OK or prep.FAILED (gate_* in env.sh). stdout and stderr of a seed go to separate files, because the engine's log lines are not newline-terminated and a shared file can glue the SEEDED line to one of them; every exit path writes a marker.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
mkdir -p "$BASE/tmpl"; gate_begin prep
fail() { echo "prep.sh: $*" >&2; gate_fail "$*"; exit 1; }
[ -e "$ENGINE_JAR" ] || bash "$H/fetch_jars.sh" "$ENGINE_VERSION" "$JARS" || fail "no engine jars at $JARS and fetch_jars.sh failed"
[ "$(sha256sum < "$ENGINE_JAR" | cut -d' ' -f1)" = "$ENGINE_JAR_SHA" ] || fail "engine jar sha256 differs: $ENGINE_JAR"
CP=$(cp_of)
for v in $JDKS; do
  d=$(jdkdir "$v"); [ -x "$d/bin/javac" ] || fail "no javac in $d (JDKBASE must hold jdk21/ and jdk25/ JDK trees)"
  rm -rf "${BASE:?}/classes$v"; mkdir -p "$BASE/classes$v"
  "$d/bin/javac" --add-modules jdk.incubator.vector -cp "$CP" -d "$BASE/classes$v" "$H"/src/*.java 2>&1 | grep -v -e '^Note:' -e incubating -e '^warning' -e '^[0-9]* warning' ; [ "${PIPESTATUS[0]}" = 0 ] || fail "javac failed for jdk $v"
  [ -e "$BASE/classes$v/CrashStudy.class" ] && [ -e "$BASE/classes$v/ConcStudy.class" ] || fail "classes missing for jdk $v"
  "$d/bin/java" --add-modules jdk.incubator.vector -cp "$CP:$BASE/classes$v" CrashStudy selftest > "$BASE/selftest$v.out" 2>&1 || { cat "$BASE/selftest$v.out" >&2; fail "CrashStudy selftest failed for jdk $v"; }
  echo "INFO jdk$v compiled: $("$d/bin/java" -version 2>&1 | head -1)"
done
J25=$(jdkdir 25)/bin/java; FL=$(jflags_of 25 "$HEAP_B")
seed() { # seed CLASS DIR N0: stdout (the SEEDED line) and stderr (engine log) go to separate files; the engine's log lines are not newline-terminated at the moment the main thread prints, so one shared file can glue SEEDED to the end of a log line
  [ -e "$2.seeded" ] && return 0
  local o="$BASE/tmpl/seed-$(basename "$2")"
  # shellcheck disable=SC2086
  taskset -c "$CPUS" "$J25" $FL -Dvcc.engine.build="$ENGINE_BUILD" -cp "$CP:$BASE/classes25" "$1" seed "$2" "$3" > "$o.out" 2> "$o.err"; local rc=$?
  if [ $rc = 0 ] && grep -q '^SEEDED ' "$o.out"; then touch "$2.seeded"; return 0; fi
  echo "prep.sh: seed $1 $2 rc=$rc; stdout and the end of stderr follow" >&2; cat "$o.out" >&2; tail -n 15 "$o.err" >&2; return 1
}
seed CrashStudy "$BASE/tmpl/a-n$A_N0" "$A_N0" || fail "seed A failed"
for n in $B_SIZES $LIGHT_SIZES 1000; do seed ConcStudy "$BASE/tmpl/b-n$n" "$n" || fail "seed B n$n failed"; done
{ echo "prepared $(date -Is) on $(uname -r)"; sha256sum "$ENGINE_JAR" "$H"/src/*.java; for v in $JDKS; do "$(jdkdir "$v")/bin/java" -version 2>&1 | head -1; done; du -sh "$BASE"/tmpl/*; } > "$BASE/prep.txt"
gate_ok; echo "PREP DONE $BASE"

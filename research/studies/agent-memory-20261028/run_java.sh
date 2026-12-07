#!/usr/bin/env bash
# REMOVE WHEN: the agent-memory-20261028 study is reported or dropped. run_java.sh UNIT ARM DBCOPY: ONE run of AgentMemoryJava.java (the `java-default` arm: the am.py workload through the engine API, no Python, no bindings)
# in an eclipse-temurin:25-jdk container (javac inside, the jars of the matched wheel pair read-only, the prep data read-only, a private work dir under $WORK = ~/build-scratch, never /tmp), pinned to $CPUS (default 6,7) with --cpuset-cpus.
# Never times by itself: run_one.sh (arm java-default) calls it, run_ab.sh (night_lib.sh, night_take = the shared timed lock, night_arm_gate) is the only caller on 6,7 and exports CS_FROM_RUN_AB=1; on 6,7 this script refuses without it (exit 4).
# stdout = the INFO / RESULT / SUMMARY / CHECK lines of AgentMemoryJava (run_one.sh filters them like the Python arms'). DBCOPY is the per-run copy of the prebuilt database that run_one.sh made (deleted by run_one.sh).
# Env: CPUS, JARS (default ~/build-scratch/jars-e353330c5c/arcadedb-lib: the jars of engine e353330c5c, the engine of the matched JVM and native wheels; its engine jar is byte-identical to the one inside the JVM wheel), JAVA_IMAGE, JAVA_MEM_GB (container limit, default 7),
# AM_PREP AM_T AM_EXT AM_POLL AM_QPT AM_EF AM_HEAP AM_WALLCAP AM_INSBASE AM_ENGINE_BUILD (from env.sh and run_one.sh, same as am.py).
# JVM flags = exactly the ones arcadedb/jvm.py (_build_jvm_args) gives the Python JVM arm, read from the pinned wheel: --add-modules=jdk.incubator.vector, -Djava.awt.headless=true, --enable-native-access=ALL-UNNAMED, --sun-misc-unsafe-memory-access=allow,
# -Dfile.encoding=UTF8, the three --add-opens, -Darcadedb.polyglotEngineEnabled=false, -XX:+UseCompactObjectHeaders (the wheel's default on JDK 25, which is also our laptop practice), -Xmx$AM_HEAP (4g, as start_jvm(heap_size="4g")), no -Xms, default GC, no AOT cache
# (aot is off by default in the wheel). The wheel's bundled JRE is 25.0.4.1; the image's java.version is printed in the INFO line. The class path is the wheel's jar list (java-classpath.txt: 70 jars, without the python bridge jar).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh" || exit 1; UNIT=${1:?unit}; ARM=${2:?arm}; DB=${3:?db copy}; CPUS=${CPUS:-6,7}
[ "$CPUS" = 6,7 ] && [ -z "${CS_FROM_RUN_AB:-}" ] && { echo "run_java.sh: cores 6,7 only through run_ab.sh (shared timed lock, night_take): refusing" >&2; exit 4; }
JARS=${JARS:-$HOME/build-scratch/jars-e353330c5c/arcadedb-lib}; IMAGE=${JAVA_IMAGE:-eclipse-temurin:25-jdk}; MEM_GB=${JAVA_MEM_GB:-7}
[ -d "$DB" ] && [ -s "$H/AgentMemoryJava.java" ] && [ -s "$H/java-classpath.txt" ] || { echo "run_java.sh: missing $DB or the Java sources" >&2; exit 3; }
[ -d "$AM_PREP" ] || { echo "run_java.sh: AM_PREP ($AM_PREP) is not set or missing" >&2; exit 3; }
while read -r j; do [ -s "$JARS/$j" ] || { echo "run_java.sh: jar $j missing in $JARS" >&2; exit 3; }; done < "$H/java-classpath.txt"
CP=$(sed 's#^#/jars/#' "$H/java-classpath.txt" | paste -sd: -)
PRIV=$WORK/$(basename "$DB")-java; case $PRIV in "$WORK"/?*) ;; *) echo "run_java.sh: bad private dir" >&2; exit 2;; esac
rm -rf "${PRIV:?}" && mkdir -p "$PRIV/classes" "$PRIV/log" "$PRIV/tmp" || exit 3
read -r -d '' INNER <<'EOF'
set -euo pipefail
javac -cp "$CP" -d /p/classes /w/AgentMemoryJava.java
FLAGS=(--add-modules=jdk.incubator.vector -Djava.awt.headless=true --enable-native-access=ALL-UNNAMED --sun-misc-unsafe-memory-access=allow -Dfile.encoding=UTF8
  --add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED --add-opens=java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens=java.base/java.lang=ALL-UNNAMED
  -Darcadedb.polyglotEngineEnabled=false -XX:+UseCompactObjectHeaders -Darcadedb.server.logsDirectory=/p/log -XX:ErrorFile=/p/log/hs_err_pid%p.log -Djava.io.tmpdir=/p/tmp)
echo "INFO java image $(java -version 2>&1 | head -1) cpus $(nproc) heap $AM_HEAP"
exec java -Xmx"$AM_HEAP" "${FLAGS[@]}" -cp "$CP:/p/classes" AgentMemoryJava run "$UNIT" "$ARM" /db
EOF
echo "INFO java arm image $IMAGE id $(docker image inspect --format '{{.Id}}' "$IMAGE" 2> /dev/null || echo unknown) jars $JARS engine_jar_sha256 $(sha256sum < "$JARS/arcadedb-engine-26.11.1-SNAPSHOT.jar" | cut -d' ' -f1) java_sha256 $(sha256sum < "$H/AgentMemoryJava.java" | cut -d' ' -f1) cpus $CPUS mem ${MEM_GB}g"
docker run --rm --pull=never --network none --cpuset-cpus "$CPUS" -m "${MEM_GB}g" --memory-swap "${MEM_GB}g" --user "$(id -u):$(id -g)" -e HOME=/p -w /p \
  -e CP="$CP" -e UNIT="$UNIT" -e ARM="$ARM" -e AM_HEAP="${AM_HEAP:-4g}" -e AM_PREP=/data -e AM_T="${AM_T:?AM_T}" -e AM_EXT="${AM_EXT:-0}" -e AM_POLL="${AM_POLL:-10}" -e AM_QPT="${AM_QPT:-4}" -e AM_EF="${AM_EF:-100}" \
  -e AM_WALLCAP="${AM_WALLCAP:-3600}" -e AM_INSBASE="${AM_INSBASE:-100000}" -e AM_ENGINE_BUILD="${AM_ENGINE_BUILD:-}" \
  -v "$JARS":/jars:ro -v "$H":/w:ro -v "$AM_PREP":/data:ro -v "$DB":/db -v "$PRIV":/p "$IMAGE" bash -c "$INNER" < /dev/null
rc=$?
rm -rf "${PRIV:?}"
exit "$rc"

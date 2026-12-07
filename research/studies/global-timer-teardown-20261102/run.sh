#!/usr/bin/env bash
# REMOVE WHEN: the global-timer-teardown finding is filed upstream (or dropped). run.sh: (1) GlobalTimerRepro on JDK 25 and 21 against the engine jars of
# main f9d9942762 (container, cores 12,13, -m 2g); (2) ce_teardown.py against the CE native library img/A of the Oracle study (GraalVM CE 25.4.4.1.1, the
# native-opt -O3 image), on the Python tree x/dev1, under timeout 120 s (exit 124 = the teardown hung). MEASURE-QUEUE line (MEASURE 0, about 3 min).
set -u
H=$(cd "$(dirname "$0")" && pwd); J=$HOME/build-scratch/jars-f9d9942762; O=$HOME/build-scratch/global-timer-teardown-20261102; mkdir -p "$O"
G=$HOME/build-scratch/oracle-graalvm-eval-e353330c5c; LIB=$G/img/A/libarcadedb.so; TREE=$G/x/dev1
grep -q f9d99427622f8a93ca0105ff5eeeb66c7b061f51 "$J/BUILD-INFO.txt" || { echo "jars of f9d9942762 missing"; exit 1; }
for jdk in 25 21; do
  timeout 600 docker run --rm --name "gtimer-jdk$jdk" --cpuset-cpus 12,13 -m 2g -v "$J/arcadedb-lib:/jars:ro" -v "$H:/w:ro" -w /tmp "eclipse-temurin:${jdk}-jdk" bash -c \
    "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/GlobalTimerRepro.java && java -Xmx1g --add-modules jdk.incubator.vector -cp '/jars/*:/tmp/c' GlobalTimerRepro /tmp/db" > "$O/java-jdk$jdk.log" 2>&1
  echo "jdk$jdk rc=$?"; grep -aoE "(CHECK|RESULT) .*" "$O/java-jdk$jdk.log"
done
rm -rf "${O:?}/cedb"
env -u PYTHONPATH ARCADEDB_BACKEND=native ARCADEDB_NATIVE_LIB="$LIB" PYTHONPATH="$TREE" timeout --kill-after=10 120 \
  taskset -c 12,13 uv run --no-project --offline --python 3.12 --with numpy==2.5.4 python "$H/ce_teardown.py" "$O/cedb" > "$O/ce.log" 2>&1
echo "ce rc=$? (124 = the teardown hung for 120 s)"; grep -aoE "(INFO|RESULT) .*" "$O/ce.log"; grep -a -m1 -E 'Traceback|Error' "$O/ce.log"
rm -rf "${O:?}/cedb"

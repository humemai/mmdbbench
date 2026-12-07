#!/usr/bin/env bash
# run.sh: compile and run BinaryRerankCost.java against the CI jars of one ArcadeDB build, in a temurin JDK container per JDK.
# REMOVE WHEN: the upstream issue drafted in ISSUE-DRAFT.md is filed and answered, or dropped.
# usage: [env] bash run.sh [JARS_DIR]      JARS_DIR defaults to ~/build-scratch/jars-614090f38f/arcadedb-lib (fetch-jars.sh layout)
# env (defaults): JDKS="21 25"  CPUS=6,7  MEM_GB=7  XMX=5g  N=100000  DIMS=1536  Q=1000  WARM=5  PASSES=5  RECALL=false  TAG=""
#                 TIMED=0 (1 = hold the timed lock ~/build-scratch/laptop-timed.lock for the whole run, as the timed queue does)
#                 OUT=$HOME/build-scratch/tmp/binary-rerank-cost (DB files, per JDK, deleted after each run; results go to out-jdk<N><TAG>.txt beside this script)
# Smoke (untimed, small): CPUS=14,15 MEM_GB=3 XMX=2g N=5000 Q=200 WARM=2 PASSES=2 RECALL=true TAG=-smoke bash run.sh
set -euo pipefail
D=$(cd "$(dirname "$0")" && pwd)
JARS=${1:-$HOME/build-scratch/jars-614090f38f/arcadedb-lib}
JDKS=${JDKS:-"21 25"}; CPUS=${CPUS:-6,7}; MEM_GB=${MEM_GB:-7}; XMX=${XMX:-5g}
N=${N:-100000}; DIMS=${DIMS:-1536}; Q=${Q:-1000}; WARM=${WARM:-5}; PASSES=${PASSES:-5}; RECALL=${RECALL:-false}
OUT=${OUT:-$HOME/build-scratch/tmp/binary-rerank-cost}; TAG=${TAG:-}
[ -s "$JARS/arcadedb-engine-26.11.1-SNAPSHOT.jar" ] || { echo "no engine jar in $JARS" >&2; exit 2; }
# classpath as the study's harness: engine, network and every third-party jar; the server-side arcadedb-* modules stay out
CP=""
for j in "$JARS"/*.jar; do
  b=${j##*/}
  case $b in arcadedb-engine-*|arcadedb-network-*) CP="$CP:/jars/$b" ;; arcadedb-*) ;; *) CP="$CP:/jars/$b" ;; esac
done
CP=${CP#:}
if [ "${TIMED:-0}" = 1 ]; then
  exec 8> "$HOME/build-scratch/laptop-timed.lock"
  t0=$SECONDS
  until flock -w 30 8; do
    [ $((SECONDS - t0)) -ge 3600 ] && { echo "could not take the timed lock in 3600 s" >&2; exit 75; }
  done
  echo "holding the timed lock after $((SECONDS - t0)) s"
fi
{
  echo "engine jar sha256: $(sha256sum "$JARS"/arcadedb-engine-*.jar | cut -d' ' -f1)"
  echo "jvector jar sha256: $(sha256sum "$JARS"/jvector-*.jar | cut -d' ' -f1)"
  echo "cpus=$CPUS mem=${MEM_GB}g xmx=$XMX"
} > "$D/out-env$TAG.txt"
for JDK in $JDKS; do
  W=$OUT/jdk$JDK
  R=$D/out-jdk$JDK$TAG.txt
  mkdir -p "$W/cls" "$W/disk"
  docker run --rm --pull=never --network none --cpuset-cpus "$CPUS" -m "${MEM_GB}g" --memory-swap "${MEM_GB}g" \
    --user "$(id -u):$(id -g)" -e HOME=/w -v "$D:/r:ro" -v "$JARS:/jars:ro" -v "$W:/w" -w /w "eclipse-temurin:$JDK-jdk" bash -c "
      set -e
      java -version 2>&1 | head -1
      javac -cp '$CP' -d /w/cls /r/BinaryRerankCost.java
      java -Xmx$XMX --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/w/cls:$CP' BinaryRerankCost \
        n=$N dims=$DIMS q=$Q warm=$WARM passes=$PASSES recall=$RECALL dir=/w/disk" > "$R" 2>&1 &&
    grep -q '^C / A at p50' "$R" || { echo "JDK $JDK failed, see $R" >&2; exit 3; }
  rm -rf "${W:?}/disk" "${W:?}/cls"
  echo "JDK $JDK done: $R"
done
echo ALLDONE

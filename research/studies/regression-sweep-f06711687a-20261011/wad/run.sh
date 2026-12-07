#!/usr/bin/env bash
# run.sh ARM(main|prev) JDK(25|21) CLASS [program args after the db dir...]
# One container JVM: cores 6-7 (CORES env), nice 19, -m 4g, -Xmx2g, non-root, sources ./src. main = N = f06711687a jars, prev = O = 89100cb279 jars.
# Output out/CLASS[.TAG].ARM-jdkJDK.txt. JOPTS_EXTRA adds -D flags.
# REMOVE WHEN: this hunt (wrong-answer-diff-20261010) is closed and its report is delivered.
set -uo pipefail
H=$(dirname "$(readlink -f "$0")"); W=$BUILD_SCRATCH/wad-20261011
ARM=$1; JDK=$2; CLS=$3; shift 3
LD=$(readlink -f $W/lib-$ARM); OUT=$H/out/$CLS${TAG:+.$TAG}.$ARM-jdk$JDK.txt; mkdir -p $H/out $W/cls-$ARM-$JDK $W/db
while [ -e ~/build-scratch/.laptop-quiet ]; do sleep 60; done
for i in $(seq 1 120); do a=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); [ "$a" -ge 12000 ] && break; sleep 60; done; [ "$a" -lt 12000 ] && { echo "memory gate: $a MB"; exit 4; }
JOPT="-Xmx2g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED ${JOPTS_EXTRA:-}"
[ "$JDK" = 25 ] && JOPT="$JOPT -XX:+UseCompactObjectHeaders"
DB=$W/db/$CLS-$ARM-$JDK; rm -rf $DB; mkdir -p $DB
docker run --rm --name wad-$CLS-$ARM-$JDK --cpuset-cpus ${CORES:-14-15} -m 4g --user $(id -u):$(id -g) -v $LD:/alib:ro -v $H/${SRC:-src}:/src:ro -v $W:/w eclipse-temurin:$JDK-jdk \
  sh -c "mkdir -p /w/cls-$ARM-$JDK; javac -nowarn -cp '/alib/*' -d /w/cls-$ARM-$JDK /src/*.java 2>&1 | grep -v '^Note'; nice -n 19 java $JOPT -cp '/alib/*:/w/cls-$ARM-$JDK' $CLS /w/db/$CLS-$ARM-$JDK $*" > $OUT 2>&1
echo "EXIT $?" >> $OUT; rm -rf $DB; grep -cE "^MISMATCH" $OUT; grep -E "^EXIT" $OUT

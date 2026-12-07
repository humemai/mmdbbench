#!/usr/bin/env bash
# run2.sh ARM JDK CLASS: like run.sh but compiles src2/*.java only (the minimal repros), one container JVM on cores 12-15.
set -uo pipefail
H=$(dirname "$(readlink -f "$0")"); W=$BUILD_SCRATCH/validity-graph-20261008
ARM=$1; JDK=$2; CLS=$3; shift 3
LD=$(readlink -f $W/lib-$ARM); OUT=$H/out/$CLS.$ARM-jdk$JDK.txt; mkdir -p $H/out $W/cls2-$ARM-$JDK $W/db
JOPT="-Xmx2g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED"
[ "$JDK" = 25 ] && JOPT="$JOPT -XX:+UseCompactObjectHeaders"
DB=$W/db/$CLS-$ARM-$JDK; rm -rf $DB; mkdir -p $DB
docker run --rm --name vg2-$CLS-$ARM-$JDK --cpuset-cpus 12-15 -m 4g --user $(id -u):$(id -g) -v $LD:/alib:ro -v $H/src2:/src:ro -v $W:/w eclipse-temurin:$JDK-jdk \
  sh -c "javac -nowarn -cp '/alib/*' -d /w/cls2-$ARM-$JDK /src/$CLS.java 2>&1 | grep -v '^Note'; java $JOPT -cp '/alib/*:/w/cls2-$ARM-$JDK' $CLS /w/db/$CLS-$ARM-$JDK $*" 2>&1 | grep -vE "^\s+at |^java.nio|^WARNING|log|Graal|JVMCI|polyglot|runtime-optimization|^\s*$|^The following|^For more|^Execution|^To disable|INFO " > $OUT
echo "EXIT ${PIPESTATUS[0]}" >> $OUT; rm -rf $DB; cat $OUT

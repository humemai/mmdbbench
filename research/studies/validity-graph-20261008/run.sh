#!/usr/bin/env bash
# run.sh ARM(main|official) JDK(25|21) CLASS [program args after the db dir...]
# One container JVM: cores 12-15, -m 4g, -Xmx2g, non-root. Sources in ./src, libs under ~/build-scratch/validity-graph-20261008/lib-ARM.
# Output out/CLASS[.TAG].ARM-jdkJDK.txt (TAG from env TAG). JOPTS_EXTRA adds -D flags.
set -uo pipefail
H=$(dirname "$(readlink -f "$0")"); W=$BUILD_SCRATCH/validity-graph-20261008
ARM=$1; JDK=$2; CLS=$3; shift 3
LD=$(readlink -f $W/lib-$ARM); OUT=$H/out/$CLS${TAG:+.$TAG}.$ARM-jdk$JDK.txt; mkdir -p $H/out $W/cls-$ARM-$JDK $W/db
JOPT="-Xmx2g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED ${JOPTS_EXTRA:-}"
[ "$JDK" = 25 ] && JOPT="$JOPT -XX:+UseCompactObjectHeaders"
DB=$W/db/$CLS-$ARM-$JDK; rm -rf $DB; mkdir -p $DB
docker run --rm --name vg-$CLS-$ARM-$JDK --cpuset-cpus 12-15 -m 4g --user $(id -u):$(id -g) -v $LD:/alib:ro -v $H/src:/src:ro -v $W:/w eclipse-temurin:$JDK-jdk \
  sh -c "javac -nowarn -cp '/alib/*' -d /w/cls-$ARM-$JDK /src/*.java 2>&1 | grep -v '^Note'; java $JOPT -cp '/alib/*:/w/cls-$ARM-$JDK' $CLS /w/db/$CLS-$ARM-$JDK $*" > $OUT 2>&1
echo "EXIT $?" >> $OUT; rm -rf $DB; grep -cE "^MISMATCH" $OUT; grep -E "^EXIT" $OUT

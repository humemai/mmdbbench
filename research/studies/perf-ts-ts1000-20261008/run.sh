#!/usr/bin/env bash
# run.sh JDKDIR LIBDIR [hosts]: compile and run TsGroupByTag on JDKDIR against the engine jars in LIBDIR (cores 10-11)
J=$1; L=$2; H=${3:-200}; D=$(mktemp -d ~/build-scratch/perf-ts/repro/run-XXXX); cp "$(dirname "$0")/TsGroupByTag.java" $D/
CP=$(ls $L/*.jar | grep -v 'ha-raft' | tr '\n' ':')
$J/bin/javac -nowarn -cp "$CP" -d $D $D/TsGroupByTag.java 2>&1 | grep -v '^Note'
EXTRA=""; [ "$(basename $J)" = t25 ] && [ -z "$NOCOH" ] && EXTRA="-XX:+UseCompactObjectHeaders"
taskset -c 10-11 $J/bin/java -Xmx4g $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "$CP$D" TsGroupByTag $D/db $H 2>&1 | grep '^RESULT\|Exception\|Error'
rm -rf $D

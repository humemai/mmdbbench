#!/usr/bin/env bash
# run.sh LIB(42c|oct|...) JDK(25|21) [rounds]: compile and run LimitInterruptClose against ~/build-scratch/hunt-graph/lib-LIB, cores 0-3
L=$1; JDK=$2; shift 2; D=~/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/limit-interrupt-close
T=$(mktemp -d ~/build-scratch/run-lic-XXXXXX); mkdir -p $T/cls $T/disk; cp $D/LimitInterruptClose.java $T/
RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 0-3 -m 6g -e HOME=/w -v $T:/w -v $HOME/build-scratch/hunt-graph/lib-$L:/alib:ro -w /w eclipse-temurin:$JDK-jdk"
$RUN javac -nowarn -cp '/alib/*' -d /w/cls LimitInterruptClose.java 2>&1 | grep -v '^Note' || true
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
$RUN java -Xmx4g $EXTRA ${JOPTS} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/w/cls' LimitInterruptClose /w/disk/db "$@" > $T/full.log 2>&1
grep -E "^engine|^round|rounds clean" $T/full.log
echo "log: ClosedByInterruptException x$(grep -c ClosedByInterruptException $T/full.log), 'some files that are closed' x$(grep -c 'has some files that are closed' $T/full.log), 'closed on read' x$(grep -c 'was closed on read' $T/full.log)"
cp $T/full.log $D/last-$L-jdk$JDK.log; rm -rf $T

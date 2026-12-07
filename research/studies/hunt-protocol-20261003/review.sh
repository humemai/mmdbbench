#!/usr/bin/env bash
# review.sh: my review re-run of every draft's repro on cecb369df9 (lib-cecb), Temurin 25 and 21, out/review/NAME-cecb-JDK.out
H=$(cd "$(dirname "$0")" && pwd); mkdir -p $H/out/review
CD=~/build-scratch/hunt-proto/clientdeps/lib; LD=~/build-scratch/hunt-proto/lib-cecb
for N in HttpListParam HttpFloatParams HttpBigNumberParam HttpCypherNodeDatetime HttpSessionCommitAfterError PgListBinary PgMixedList PgSchemalessPrepared BoltNodeId HttpTemporalList; do
  for J in 25 21; do
    T=$(mktemp -d ~/build-scratch/hunt-proto/review-XXXXXX); mkdir -p $T/cls $T/disk; cp $H/repro/$N.java $T/
    NAME=huntproto-review-$$-$RANDOM
    RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 4-15 -m 10g -e HOME=/w -v $T:/w -v $LD:/alib:ro -v $CD:/clib:ro -w /w"
    $RUN --name $NAME-c eclipse-temurin:$J-jdk javac -nowarn -cp '/alib/*:/clib/*' -d /w/cls $N.java > $T/javac.log 2>&1
    EXTRA=""; [ "$J" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
    timeout 600 $RUN --name $NAME eclipse-temurin:$J-jdk java -Xmx4g $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED \
      -cp '/alib/*:/clib/*:/w/cls' $N /w/disk > $H/out/review/$N-cecb-$J.out 2> $H/out/review/$N-cecb-$J.err
    RC=$?; [ $RC = 124 ] && docker kill $NAME > /dev/null 2>&1
    echo "exit=$RC" >> $H/out/review/$N-cecb-$J.err; grep -v '^Note' $T/javac.log >> $H/out/review/$N-cecb-$J.err
    rm -rf $T; echo "done $N $J rc=$RC"
  done
done
echo "=== REVIEW DONE"

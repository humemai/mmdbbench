#!/usr/bin/env bash
# final.sh NAME... : compiles and runs repro/NAME.java on cecb369df9 (Temurin 25 and 21), 417314c18 (25) and 26.9.1 (25).
# stdout -> out/final/NAME-LIB-JDK.out, stderr -> out/final/NAME-LIB-JDK.err. The server runs in-process; its databases
# live under a fresh directory on ~/build-scratch (real disk). Cores 4-15.
H=$(cd "$(dirname "$0")" && pwd); mkdir -p $H/out/final
CD=~/build-scratch/hunt-proto/clientdeps/lib
for N in "$@"; do
  for combo in cecb:25 cecb:21 oct:25 2691:25; do
    L=${combo%%:*}; J=${combo##*:}; LD=~/build-scratch/hunt-proto/lib-$L
    T=$(mktemp -d ~/build-scratch/hunt-proto/final-XXXXXX); mkdir -p $T/cls $T/disk; cp $H/repro/$N.java $T/
    NAME=huntproto-final-$$-$RANDOM
    RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 4-15 -m 10g -e HOME=/w -v $T:/w -v $LD:/alib:ro -v $CD:/clib:ro -w /w"
    $RUN --name $NAME-c eclipse-temurin:$J-jdk javac -nowarn -cp '/alib/*:/clib/*' -d /w/cls $N.java > $T/javac.log 2>&1
    EXTRA=""; [ "$J" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
    timeout 600 $RUN --name $NAME eclipse-temurin:$J-jdk java -Xmx4g $EXTRA --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED \
      -cp '/alib/*:/clib/*:/w/cls' $N /w/disk > $H/out/final/$N-$L-$J.out 2> $H/out/final/$N-$L-$J.err
    RC=$?; [ $RC = 124 ] && docker kill $NAME > /dev/null 2>&1
    echo "exit=$RC" >> $H/out/final/$N-$L-$J.err
    grep -v '^Note' $T/javac.log >> $H/out/final/$N-$L-$J.err
    rm -rf $T
    echo "== $N $L $J"; cat $H/out/final/$N-$L-$J.out
  done
done

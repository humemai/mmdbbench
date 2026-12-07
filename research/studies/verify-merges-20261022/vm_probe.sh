#!/usr/bin/env bash
# REMOVE WHEN: the four merges of 2026-10-22 are verified, commented, and the inbox acked (see vm_job.sh).
# usage: vm_probe.sh SHA10 JARDIR BASEJARDIR : the original reproducer of the merge's issue on the merge jar (and on the base jar 564fcc964f as control), JDK 25 then 21.
set -u
S=$1; JAR=$2; BASE=$3; N=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/verify-merges-20261022; L=$N/logs; V=$HOME/build-scratch/vm; mkdir -p $V
JOPTS="--add-opens java.base/java.util.concurrent.atomic=ALL-UNNAMED --add-opens java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens java.base/java.lang=ALL-UNNAMED --add-opens java.base/java.nio=ALL-UNNAMED --add-opens java.base/sun.nio.ch=ALL-UNNAMED --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Dpolyglot.engine.WarnInterpreterOnly=false"
# jr JDK LIBROOT DIR MEM_G XMX CPUS ARGS... : java source-launcher run of /src/<Program>.java inside docker; the DB directory DIR is /d
jr() { local J=$1 LIB=$2 D=$3 MEM=$4 XMX=$5 CPUS=$6; shift 6; local X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
  docker run --rm --name vm-$S-$$-$RANDOM --cpuset-cpus $CPUS -m ${MEM}g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v "$LIB/arcadedb-lib:/alib:ro" -v "$N/src:/src:ro" -v "$HOME/bench-data/dense1m:/bd/bench-data/dense1m:ro" \
    eclipse-temurin:$J-jdk nice -n 10 java -Xmx${XMX} $X $JOPTS -Duser.home=/bd -cp '/alib/*' "$@"; }
case $S in
d499b7e9c6) # #10568: PRODUCT reopen with nothing deleted
  ROWS=100000; REPS=3
  for J in 25 21; do
    D=$V/pq-$S-$J; rm -rf $D; mkdir -p $D
    for spec in "PRODUCT $JAR new" "NONE $JAR new" "PRODUCT $BASE old"; do set -- $spec
      echo "build $1 by $3 engine JDK $J"; jr $J $2 $D 6 3g 8-11 /src/PqReopenProbe.java build $1 /d/db-$1-$3 $ROWS > $L/pq-$S-jdk$J-build-$1-$3.log 2>&1; grep -h '^PROBE' $L/pq-$S-jdk$J-build-$1-$3.log
    done
    for spec in "PRODUCT new $JAR merge" "NONE new $JAR merge" "PRODUCT old $JAR merge" "PRODUCT old $BASE base" "PRODUCT new $BASE base"; do set -- $spec
      [ "$2-$4" = "new-base" ] && continue   # a fixed-format index on the base engine is not a case anyone has
      for r in $(seq 1 $REPS); do
        rm -rf $D/run; cp -a $D/db-$1-$2 $D/run
        jr $J $3 $D 6 3g 8-11 /src/PqReopenProbe.java reopen $1 /d/run 0 > $L/pq-$S-jdk$J-reopen-$1-built$2-on$4-$r.log 2>&1
        echo "reopen $1 built-by-$2 on-$4 JDK $J #$r: $(grep -h '^PROBE' $L/pq-$S-jdk$J-reopen-$1-built$2-on$4-$r.log) falseLine=$(grep -c 'Deleted vectors detected' $L/pq-$S-jdk$J-reopen-$1-built$2-on$4-$r.log)"
      done
    done
    rm -rf $D
  done ;;
ee04bd202a) # #10576: bucket insert; correctness is the PR's tests, this is the untimed probe (not a timing claim)
  for J in 25 21; do
    for eng in merge base; do LIB=$JAR; [ $eng = base ] && LIB=$BASE
      for cfg in "tiny-1M 1000000 0 fresh" "p100-300k 300000 600 fresh" "tiny-del-1M 1000000 0 delete"; do set -- $cfg
        D=$V/bk-$S-$J; rm -rf $D; mkdir -p $D
        jr $J $LIB $D 6 4g 8-11 /src/BucketProbe.java /d/x $2 $3 $4 > $L/bucket-$S-jdk$J-$eng-$1.log 2>&1
        echo "[$eng JDK $J $1] $(grep -a -h '^BP' $L/bucket-$S-jdk$J-$eng-$1.log | tr '\n' ' ')"; rm -rf $D
      done
    done
  done
  # profile share on the host JDK (async-profiler itimer), merge and base
  ASP=$HOME/build-scratch/asprof-dl/x/async-profiler-4.6-linux-x64/lib/libasyncProfiler.so
  for eng in merge base; do LIB=$JAR; [ $eng = base ] && LIB=$BASE
    for cfg in "tiny-1M 1000000 0 fresh" "tiny-del-1M 1000000 0 delete"; do set -- $cfg
      rm -rf $V/bkp; taskset -c 8-11 java -Xmx4g -agentpath:$ASP=start,event=itimer,interval=1ms,threads,collapsed,file=$L/bucket-$S-prof-$eng-$1.collapsed -cp "$LIB/arcadedb-lib/*" $N/src/BucketProbe.java $V/bkp $2 $3 $4 > $L/bucket-$S-prof-$eng-$1.log 2>&1
      echo "[$eng host-JDK25 profile $1] $(python3 -I $N/src/share.py $L/bucket-$S-prof-$eng-$1.collapsed | tr '\n' ' ')"; rm -rf $V/bkp
    done
  done ;;
088e2e9db8) # #10182
  for J in 25 21; do for eng in merge base; do LIB=$JAR; [ $eng = base ] && LIB=$BASE
    D=$V/sv-$S-$J; rm -rf $D; mkdir -p $D
    jr $J $LIB $D 4 2g 8-11 /src/SameVarGroupedCount.java /d/sv > $L/samevar-$S-jdk$J-$eng.txt 2>&1; echo "[$eng JDK $J] $(grep -a -c . $L/samevar-$S-jdk$J-$eng.txt) lines"; rm -rf $D
  done; done ;;
3daac72647) # #10507
  for J in 25 21; do for eng in merge base; do LIB=$JAR; [ $eng = base ] && LIB=$BASE
    D=$V/ro-$S-$J-$eng; rm -rf $D; mkdir -p $D
    jr $J $LIB $D 2 512m 8-11 /src/RoStale.java /d/db > $L/RoStale-$S-$eng-$J.txt 2>&1
    rm -rf $D/db; jr $J $LIB $D 2 512m 8-11 /src/RoExtra.java cases /d/db > $L/RoExtra-$S-$eng-$J.txt 2>&1
    # read-only bind mount: create on a writable mount, READ_ONLY open+close on a :ro mount, hashes before and after; a READ_WRITE open of the :ro mount must fail (control)
    rm -rf $D; mkdir -p $D; O=$L/RoMount-$S-$eng-$J.txt; : > $O
    X=""; ro() { docker run --rm --name vm-rom-$S-$$-$RANDOM --cpuset-cpus 8-11 -m 2g --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp -v "$D:/d:$1" -v "$LIB/arcadedb-lib:/alib:ro" -v "$N/src:/src:ro" \
      eclipse-temurin:$J-jdk nice -n 10 java -Xmx512m $([ $J = 25 ] && echo -XX:+UseCompactObjectHeaders) --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/RoExtra.java $2 /d/db >> $O 2>&1; }
    ro rw create; echo "--- hashes before: $(cd $D/db && md5sum statistics.json last-tx-id.bin | tr '\n' ' ')" >> $O; ro ro roopen; echo "--- hashes after: $(cd $D/db && md5sum statistics.json last-tx-id.bin | tr '\n' ' ')" >> $O; ro ro rwopen
    rm -rf $D; echo "[$eng JDK $J] RoStale $(grep -a -c RESULT $L/RoStale-$S-$eng-$J.txt) RoExtra $(grep -a -c RESULT $L/RoExtra-$S-$eng-$J.txt) RoMount $(grep -a -c . $O)"
  done; done ;;
esac
echo PROBES-DONE

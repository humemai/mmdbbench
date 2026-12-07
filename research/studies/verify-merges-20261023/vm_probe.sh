#!/usr/bin/env bash
# REMOVE WHEN: see vm_job.sh. usage: vm_probe.sh SHA10 MERGEJAR PARENTJAR ORIGJAR(564fcc964f): our original reproducers on the merge jar and on its first parent (control, the "before"), JDK 25 then 21. Untimed.
set -u
S=$1; JAR=$2; PJ=$3; OJ=$4; N=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/verify-merges-20261023; L=$N/logs; V=$HOME/build-scratch/vm; mkdir -p $V
JOPTS="--add-opens java.base/java.util.concurrent.atomic=ALL-UNNAMED --add-opens java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens java.base/java.lang=ALL-UNNAMED --add-opens java.base/java.nio=ALL-UNNAMED --add-opens java.base/sun.nio.ch=ALL-UNNAMED --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Dpolyglot.engine.WarnInterpreterOnly=false"
# jr JDK LIBROOT DIR MEM_G XMX(+flags) CPUS ARGS... : java source-launcher run of /src/<Program>.java inside docker; the work directory DIR is /d. CPUS never 6-7.
jr() { local J=$1 LIB=$2 D=$3 MEM=$4 XMX=$5 CPUS=$6; shift 6; local X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
  docker run --rm --name vm23-$S-$$-$RANDOM --cpuset-cpus $CPUS -m ${MEM}g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v "$LIB/arcadedb-lib:/alib:ro" -v "$N/src:/src:ro" \
    eclipse-temurin:$J-jdk nice -n 10 java -Xmx${XMX} $X $JOPTS -cp '/alib/*' "$@"; }
engines() { echo "merge:$JAR parent:$PJ"; }
case $S in
990b2127b1) # #10523 length(), #10560 TIMESERIES bounds, #10559 group patterns (the Cypher shapes of the issue; Neo4j answers of 2026-10-22 in src/neo-issue559.jsonl)
  for J in 25 21; do for e in $(engines); do eng=${e%%:*}; LIB=${e#*:}
    D=$V/p-$S-$J-$eng; rm -rf $D; mkdir -p $D
    jr $J $LIB $D 3 1g 8-11 /src/Len10523.java /d/len > $L/Len10523-$S-$eng-$J.txt 2>&1; rm -rf $D/len
    jr $J $LIB $D 4 2g 8-11 /src/TsIssue.java /d/ts > $L/TsIssue-$S-$eng-$J.txt 2>&1; rm -rf $D/ts
    jr $J $LIB $D 4 2g 8-11 /src/TArc.java /d/arc /src/issue559.jsonl /d/out.jsonl > $L/TArc-$S-$eng-$J.log 2>&1; cp $D/out.jsonl $L/arc-issue559-$S-$eng-$J.jsonl 2>/dev/null
    echo "[$eng JDK $J] Len: $(grep -a -c 'Q|[a-z]' $L/Len10523-$S-$eng-$J.txt) lines, disagree: $(grep -a -c DISAGREE $L/Len10523-$S-$eng-$J.txt); TsIssue ROW lines: $(grep -a -c 'ROW|' $L/TsIssue-$S-$eng-$J.txt); issue559 answers: $(grep -a -c . $L/arc-issue559-$S-$eng-$J.jsonl 2>/dev/null)"
    rm -rf $D
  done; done ;;
93a5781ed5) # #10507 (RoStale, RoExtra incl. the emptied-vector-graph row, RoMount) and #10346 (Tx10346): merge, parent (already has #10508's guards), and the original base 564fcc964f
  for J in 25 21; do for e in merge:$JAR parent:$PJ orig:$OJ; do eng=${e%%:*}; LIB=${e#*:}
    D=$V/p-$S-$J-$eng; rm -rf $D; mkdir -p $D
    jr $J $LIB $D 2 512m 8-11 /src/RoStale.java /d/db > $L/RoStale-$S-$eng-$J.txt 2>&1
    rm -rf $D/db; jr $J $LIB $D 2 512m 8-11 /src/RoExtra.java cases /d/db > $L/RoExtra-$S-$eng-$J.txt 2>&1
    rm -rf $D/db; jr $J $LIB $D 2 1g 8-11 /src/Tx10346.java /d/tx > $L/Tx10346-$S-$eng-$J.txt 2>&1
    # read-only bind mount: create on a writable mount, READ_ONLY open+close on a :ro mount, hashes before and after; a READ_WRITE open of the :ro mount must fail (control)
    rm -rf $D; mkdir -p $D; O=$L/RoMount-$S-$eng-$J.txt; : > $O
    ro() { docker run --rm --name vm23-rom-$S-$$-$RANDOM --cpuset-cpus 8-11 -m 2g --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp -v "$D:/d:$1" -v "$LIB/arcadedb-lib:/alib:ro" -v "$N/src:/src:ro" \
      eclipse-temurin:$J-jdk nice -n 10 java -Xmx512m $([ $J = 25 ] && echo -XX:+UseCompactObjectHeaders) --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/RoExtra.java $2 /d/db >> $O 2>&1; }
    ro rw create; echo "--- hashes before: $(cd $D/db && md5sum statistics.json last-tx-id.bin | tr '\n' ' ')" >> $O; ro ro roopen; echo "--- hashes after: $(cd $D/db && md5sum statistics.json last-tx-id.bin | tr '\n' ' ')" >> $O; ro ro rwopen
    rm -rf $D; echo "[$eng JDK $J] RoStale $(grep -a -c RESULT $L/RoStale-$S-$eng-$J.txt) RoExtra $(grep -a -c RESULT $L/RoExtra-$S-$eng-$J.txt) Tx10346 $(grep -a -c . $L/Tx10346-$S-$eng-$J.txt) lines, RoMount $(grep -a -c . $O)"
  done; done ;;
d8ea9ec589) # #10582: allocated bytes per inserted row, UNIQUE index, 200,000 rows, serial GC; 3 runs per engine and JDK; counts only, no time
  for J in 21 25; do for e in $(engines); do eng=${e%%:*}; LIB=${e#*:}
    for r in 1 2 3; do D=$V/p-$S-$J-$eng; rm -rf $D; mkdir -p $D
      jr $J $LIB $D 3 "1g -XX:+UseSerialGC -Xmn256m" 8-9 /src/Alloc10582.java 200000 > $L/Alloc10582-$S-$eng-$J-$r.txt 2>&1
      echo "[$eng JDK $J run $r] $(grep -a -h RESULT $L/Alloc10582-$S-$eng-$J-$r.txt | sed 's/^.*RESULT/RESULT/')"; rm -rf $D
    done
  done; done ;;
98263fb1ad) # #10575: the schema row of a GAV right after reopen
  for J in 25 21; do for e in $(engines); do eng=${e%%:*}; LIB=${e#*:}; for r in 1 2 3; do
    D=$V/p-$S-$J-$eng; rm -rf $D; mkdir -p $D
    jr $J $LIB $D 3 2g 8-11 /src/Gav10575.java /d/gav 2000 3 > $L/Gav10575-$S-$eng-$J-$r.txt 2>&1
    echo "[$eng JDK $J run $r] $(grep -a -o -h -E '(ROW|FINAL|SECOND)[|].*' $L/Gav10575-$S-$eng-$J-$r.txt | tr '\n' ' ')"; rm -rf $D
  done; done; done ;;
e382db4fbc) # #10611: vectorNeighbors arguments
  for J in 25 21; do for e in $(engines); do eng=${e%%:*}; LIB=${e#*:}
    D=$V/p-$S-$J-$eng; rm -rf $D; mkdir -p $D
    jr $J $LIB $D 2 512m 8-11 /src/Vec10611.java /d/vec > $L/Vec10611-$S-$eng-$J.txt 2>&1
    echo "[$eng JDK $J] $(grep -a -c 'CASE|' $L/Vec10611-$S-$eng-$J.txt) cases, refused: $(grep -a -c 'EXC' $L/Vec10611-$S-$eng-$J.txt)"; rm -rf $D
  done; done ;;
esac
echo PROBES-DONE

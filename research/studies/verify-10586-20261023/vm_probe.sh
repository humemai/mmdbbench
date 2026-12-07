#!/usr/bin/env bash
# REMOVE WHEN: see vm_job.sh. usage: vm_probe.sh SHA10 MERGEJAR PARENTJAR ORIGJAR(564fcc964f): PqReopenProbe (our #10568 reproducer) on the merge and the parent, plus the #10584 cases
# (an index whose .vecpq has no recorded graph = built before; a .vecpq whose recorded graph is another one = last byte of the trailer flipped). Fresh JVM per reopen, 100,000 SIFT vectors, PRODUCT 32/256. JDK 25 then 21. Untimed.
set -u
S=$1; JAR=$2; PJ=$3; OJ=$4; N=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/verify-10586-20261023; L=$N/logs; V=$HOME/build-scratch/vm; mkdir -p $V
JOPTS="--add-opens java.base/java.util.concurrent.atomic=ALL-UNNAMED --add-opens java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens java.base/java.lang=ALL-UNNAMED --add-opens java.base/java.nio=ALL-UNNAMED --add-opens java.base/sun.nio.ch=ALL-UNNAMED --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Dpolyglot.engine.WarnInterpreterOnly=false"
jr() { local J=$1 LIB=$2 D=$3 MEM=$4 XMX=$5 CPUS=$6; shift 6; local X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
  docker run --rm --name vm10586-$$-$RANDOM --cpuset-cpus $CPUS -m ${MEM}g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v "$LIB/arcadedb-lib:/alib:ro" -v "$N/src:/src:ro" -v "$HOME/bench-data/dense1m:/bd/bench-data/dense1m:ro" \
    eclipse-temurin:$J-jdk nice -n 10 java -Xmx${XMX} $X $JOPTS -Duser.home=/bd -cp '/alib/*' "$@"; }
ROWS=100000; REPS=3
for J in 25 21; do
  D=$V/pq10586-$J; rm -rf $D; mkdir -p $D
  for spec in "new $JAR" "old $PJ"; do set -- $spec
    echo "build PRODUCT by $1 engine JDK $J"; jr $J $2 $D 6 3g 8-11 /src/PqReopenProbe.java build PRODUCT /d/db-$1 $ROWS > $L/pq-jdk$J-build-$1.log 2>&1; grep -h '^PROBE' $L/pq-jdk$J-build-$1.log
    f=$(find $D/db-$1 -name '*.vecpq' | head -1); echo "VECPQ $1 JDK $J bytes=$(stat -c %s $f) tail16=$(tail -c 16 $f | xxd -p)" | tee $L/pq-jdk$J-vecpq-$1.txt
  done
  # the tampered copy: the recorded graph identity of the merge-built index is made another one (last byte of the 16-byte trailer flipped)
  cp -a $D/db-new $D/db-tamper; f=$(find $D/db-tamper -name '*.vecpq' | head -1)
  python3 -I - "$f" <<'PY'
import sys
p = sys.argv[1]; b = bytearray(open(p, 'rb').read()); b[-1] ^= 1; open(p, 'wb').write(b)
PY
  echo "VECPQ tamper JDK $J bytes=$(stat -c %s $f) tail16=$(tail -c 16 $f | xxd -p)" | tee $L/pq-jdk$J-vecpq-tamper.txt
  # case, database, engine label, engine jar
  for spec in "A new merge $JAR" "B old parent $PJ" "C old merge $JAR" "D tamper merge $JAR" "E tamper parent $PJ" "F new parent $PJ" "G old orig $OJ" "H new orig $OJ"; do set -- $spec
    for r in $(seq 1 $REPS); do
      rm -rf $D/run; cp -a $D/db-$2 $D/run; o=$L/pq-jdk$J-case$1-$2-on$3-$r.log
      jr $J $4 $D 6 3g 8-11 /src/PqReopenProbe.java reopen PRODUCT /d/run 0 > $o 2>&1
      echo "reopen case $1 (index $2, engine $3) JDK $J #$r: $(grep -h '^PROBE' $o) falseLine=$(grep -c 'Deleted vectors detected' $o) walk=$(grep -c 'Loaded graph from disk for index' $o) noGraphLine=$(grep -c 'record no graph they were built for' $o) otherGraphLine=$(grep -c 'built for another graph than the persisted one' $o) notBuiltLine=$(grep -c 'not built for it' $o)"
    done
  done
  rm -rf $D
done
echo PROBES-DONE

#!/usr/bin/env bash
# run.sh JARS_DIR TAG [N] [DIM]: DoubleBuild, index created by the builder (Python) or by SQL CREATE INDEX (the harness), then now or ifpending, on JDK 25 (docker,
# cores 4,5, -m 3g, -Xmx2g), default N=20000 x 128. Output out/TAG.txt: per step, the graph builds counted between the MARK lines, and the step seconds.
# Untimed (the counts are the evidence; seconds are information only). Run from the MEASURE lane (MEASURE 1).
set -u
J=$1; T=$2; N=${3:-20000}; DIM=${4:-128}; H=$(cd "$(dirname "$0")" && pwd); O=$H/out; mkdir -p "$O"; rc=0
JOPTS="--add-opens java.base/java.util.concurrent.atomic=ALL-UNNAMED --add-opens java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens java.base/java.lang=ALL-UNNAMED --add-opens java.base/java.nio=ALL-UNNAMED --add-opens java.base/sun.nio.ch=ALL-UNNAMED --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED"
{ echo "=== double build tag $T $(date -u +%FT%TZ) N=$N DIM=$DIM"
  echo "engine library $J: $(grep -m1 '^commit' "$J/../BUILD-INFO.txt" 2>/dev/null)"
  for how in builder sql; do for m in now ifpending; do
    L=$O/$T-$how-$m.log
    docker run --rm --cpuset-cpus 4,5 -m 3g -v "$J:/jars:ro" -v "$H:/w:ro" -w /tmp eclipse-temurin:25-jdk bash -c \
      "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/DoubleBuild.java && java -Xmx2g -XX:+UseCompactObjectHeaders $JOPTS -cp '/jars/*:/tmp/c' DoubleBuild /tmp/db $N $DIM $m $how" > "$L" 2>&1 || { rc=1; echo "$m rc=1"; }
    grep -aq 'RESULT java=' "$L" || { rc=1; echo "$m: no RESULT line (empty run)"; tail -n 15 "$L"; continue; }
    awk -v m="$m" -v how="$how" 'match($0, /MARK [a-z]+ (start|end)/) {k=substr($0, RSTART, RLENGTH); split(k, w, " "); if (w[3] == "start") s=w[2]; else print "STEP create=" how " then=" m " " substr($0, RSTART) " graph_builds=" (c[s]+0)} /Building JVector graph index/{c[s]++} match($0, /RESULT java=.*/){print substr($0, RSTART)}' "$L"
  done; done
  echo "=== done $(date -u +%FT%TZ) rc=$rc"; } > "$O/$T.txt" 2>&1
[ "$rc" -eq 0 ]

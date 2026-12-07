#!/usr/bin/env bash
# REMOVE WHEN: see run.sh. kill.sh QUANT N DIM "T1 T2 ..." : inside one container (cores 12-15, hunt-7f65-kill-*): load once, then per T: copy, start `build`, kill -9 at T seconds, verify. Output out/kill-QUANT.txt. Runs behind quiet_build.sh.
HERE=$(cd "$(dirname "$0")" && pwd); Q=$1; N=$2; DIM=$3; TS=$4; B=7f65a6e642
mkdir -p "$HERE/out" ~/build-scratch/hunt7f65; D=$(mktemp -d ~/build-scratch/hunt7f65/kill-XXXX)
cat > $D/inner.sh <<EOS
set -u
j() { java -Xmx1500m \${JOPTS:-} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/alib/*" "\$@"; }
cd /d; j /src/VecKill.java load /d/base $Q $N $DIM 2>&1 | grep -a -E "LOADED|Exception|error"
for T in $TS; do
  rm -rf /d/run; cp -r /d/base /d/run
  j /src/VecKill.java build /d/run $Q $N $DIM > /d/build.log 2>&1 &
  sleep 4; P=\$(pgrep -f "VecKill.java build" | head -1)
  sleep \$T; kill -9 \$(pgrep -f "VecKill.java build") 2>/dev/null; wait 2>/dev/null
  echo "== kill-after-launch+\${T}s+4s: \$(grep -a -c BUILD-DONE /d/build.log) done-before-kill"
  j /src/VecKill.java verify /d/run $Q $N $DIM 2>&1 | grep -a -o -E "VERIFY.*|REBUILD-ERR.*|Exception.*|SEVERE.*"
done
EOS
NEED_GB=6 $REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh docker run --rm --name hunt-7f65-kill-$Q-$$ --cpuset-cpus 12-15 -m 4g --user "$(id -u):$(id -g)" -e HOME=/d -e JOPTS="${JOPTS:-}" -v "$D:/d" -v ~/build-scratch/jars-$B/arcadedb-lib:/alib:ro -v "$HERE:/src:ro" eclipse-temurin:25-jdk nice -n 10 bash /d/inner.sh > "$HERE/out/kill-$Q.txt" 2>&1
rm -rf "$D"; grep -a -c . "$HERE/out/kill-$Q.txt"

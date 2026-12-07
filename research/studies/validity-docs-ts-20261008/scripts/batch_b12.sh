#!/usr/bin/env bash
cd $REPOS/humemai/arcadedb-embedded-python
while [ "$(ps -eo args | grep -c '[m]erge_scn.py\|[d]ocs_scn.py')" -gt 0 ]; do sleep 5; done
W=$BUILD_SCRATCH/hunt-validity-docs-ts; J=$BUILD_SCRATCH/verify-9299/jdk
H=.notes/bench/repros/validity-docs-ts-20261006
mkdir -p $W/cls-sp-pr; $J/jdk21/bin/javac -nowarn -cp "$W/lib-pr9299/*" -d $W/cls-sp-pr $H/src/SumPaths.java 2>&1 | grep -v Note
for jdk in 25 21; do
  JO="--add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Xmx512m"; [ $jdk = 25 ] && JO="$JO -XX:+UseCompactObjectHeaders"
  echo "### SumPaths pr jdk$jdk"
  rm -rf $W/run-sp; mkdir -p $W/run-sp
  systemd-run --user --scope -q -p MemoryMax=1200M -p MemorySwapMax=0 taskset -c 6-7 $J/jdk$jdk/bin/java $JO -cp "$W/cls-sp-pr:$W/lib-pr9299/*" SumPaths $W/run-sp/db 2>&1 | sed 's/.*TimeSeries SIMD vector ops enabled//' | grep "^ArcadeDB\|^push-down\|^generic\|Exception" | cut -c1-300
done
rm -rf $W/run-sp

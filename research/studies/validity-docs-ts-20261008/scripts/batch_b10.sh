#!/usr/bin/env bash
cd $REPOS/humemai/arcadedb-embedded-python
W=$BUILD_SCRATCH/hunt-validity-docs-ts; J=$BUILD_SCRATCH/verify-9299/jdk
H=.notes/bench/repros/validity-docs-ts-20261006
D=$H/scripts
for t in main off; do L=lib-main-cdb2df25be; [ $t = off ] && L=lib-official; mkdir -p $W/cls-sp-$t; $J/jdk21/bin/javac -nowarn -cp "$W/$L/*" -d $W/cls-sp-$t $H/src/SumPaths.java 2>&1 | grep -v Note; done
for jdk in 25 21; do for b in main off; do
  L=lib-main-cdb2df25be; [ $b = off ] && L=lib-official
  JO="--add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Xmx512m"; [ $jdk = 25 ] && JO="$JO -XX:+UseCompactObjectHeaders"
  echo "### SumPaths $b jdk$jdk"
  rm -rf $W/run-sp; mkdir -p $W/run-sp
  systemd-run --user --scope -q -p MemoryMax=1200M -p MemorySwapMax=0 taskset -c 6-7 $J/jdk$jdk/bin/java $JO -cp "$W/cls-sp-$b:$W/$L/*" SumPaths $W/run-sp/db 2>&1 | sed 's/.*TimeSeries SIMD vector ops enabled//' | grep "^ArcadeDB\|^push-down\|^generic\|Exception" | cut -c1-300
done; done
rm -rf $W/run-sp
run() { s=$1; shift; echo "### $s $*"; uv run --no-config --with duckdb --with numpy python -W ignore -u $D/$s "$@" 2>&1 | grep -v "^  sql\|^   settle" | cut -c1-600; }
run sorted_scn.py 50000 112 nulls pr 25 sorted,default

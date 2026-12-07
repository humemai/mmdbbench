#!/usr/bin/env bash
# the newest main (5d662fb809): the candidate first, then the main batteries
cd $REPOS/humemai/arcadedb-embedded-python
W=$BUILD_SCRATCH/hunt-validity-docs-ts; J=$BUILD_SCRATCH/verify-9299/jdk
H=.notes/bench/repros/validity-docs-ts-20261006; D=$H/scripts
mkdir -p $W/cls-new $W/cls-sp-new
$J/jdk21/bin/javac -nowarn -cp "$W/lib-main-5d662fb809/*" -d $W/cls-new $H/src/Hunt.java 2>&1 | grep -v Note
$J/jdk21/bin/javac -nowarn -cp "$W/lib-main-5d662fb809/*" -d $W/cls-sp-new $H/src/SumPaths.java 2>&1 | grep -v Note
for jdk in 25 21; do
  JO="--add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Xmx512m"; [ $jdk = 25 ] && JO="$JO -XX:+UseCompactObjectHeaders"
  echo "### SumPaths new jdk$jdk"
  rm -rf $W/run-sp; mkdir -p $W/run-sp
  systemd-run --user --scope -q -p MemoryMax=1200M -p MemorySwapMax=0 taskset -c 6-7 $J/jdk$jdk/bin/java $JO -cp "$W/cls-sp-new:$W/lib-main-5d662fb809/*" SumPaths $W/run-sp/db 2>&1 | sed 's/.*TimeSeries SIMD vector ops enabled//' | grep "^ArcadeDB\|^push-down\|^generic\|Exception" | cut -c1-300
done
rm -rf $W/run-sp
run() { s=$1; shift; echo "### $s $*"; uv run --no-config --with duckdb --with numpy python -W ignore -u $D/$s "$@" 2>&1 | grep -v "^  sql\|^   settle" | grep -v "x.having" | cut -c1-500; }
run docs_scn.py 50000 tpch 301 new 25 3
run docs_scn.py 50000 nulls 302 new 25 3
run docs_oltp.py 50000 neg 1000 1000 304 new 25
run idx_scn.py 3000 sparse 305 new 25
run churn_scn.py 150 306 new 25
run ts_scn.py regular 100 2160 307 new 25
run ts_scn.py edge 20 720 308 new 25
run ts_scn.py nulls 100 720 309 new 25
run merge_scn.py 8 4000 50 312 new 25 1
run sorted_scn.py 50000 311 tpch new 25 sorted,default
run sorted_scn.py 50000 312 nulls new 25 sorted,default
run crash_scn.py ts new 25 regular 100 720 313 sealed

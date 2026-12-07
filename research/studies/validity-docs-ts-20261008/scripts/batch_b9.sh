#!/usr/bin/env bash
# JDK 21 reruns of the main scenarios on both builds
cd $REPOS/humemai/arcadedb-embedded-python
while [ "$(ps -eo args | grep -c '[b]atch_b8.sh')" -gt 0 ] || [ "$(ps -eo args | grep -c '[b]atch_b7.sh')" -gt 0 ] || [ "$(ps -eo args | grep -c '[b]atch_b6.sh')" -gt 0 ] || [ "$(ps -eo args | grep -c '[b]atch_b5.sh')" -gt 0 ]; do sleep 5; done
D=.notes/bench/repros/validity-docs-ts-20261006/scripts
run() { s=$1; shift; echo "### $s $*"; uv run --no-config --with duckdb --with numpy python -W ignore -u $D/$s "$@" 2>&1 | grep -v "^  sql\|^   settle" | cut -c1-700; }
run docs_scn.py 50000 tpch 81 main,off 21
run docs_scn.py 50000 nulls 82 main,off 21
run docs_scn.py 50000 edge 83 main,off 21
run docs_oltp.py 50000 neg 1000 1000 84 main,off 21
run idx_scn.py 3000 sparse 85 main,off 21
run ts_scn.py regular 100 2160 86 main,off 21
run ts_scn.py edge 20 720 87 main,off 21
run ts_scn.py nulls 100 720 88 main,off 21
run ts_scn.py ooo 100 720 89 main,off 21
run ts_scn.py hot 21 360 90 main,off 21
run churn_scn.py 150 91 main,off 25
run churn_scn.py 150 92 main,off 21
run churn_scn.py 400 93 main,off 25
DOCS_HEAVY=1 run docs_scn.py 100000 tpch 101 main,off 25 3 12
DOCS_HEAVY=1 run docs_scn.py 100000 skew 102 main,off 25 1 4
DOCS_HEAVY=1 run docs_scn.py 100000 nulls 103 main,off 25 3 12
run sorted_scn.py 50000 tpch 111 pr 25 sorted,default
run sorted_scn.py 50000 nulls 112 pr 25 sorted,default
run sorted_scn.py 50000 edge 113 pr 25 sorted,default
run sorted_scn.py 50000 skew 114 pr 25 sorted,default
run sorted_scn.py 300000 tpch 115 pr 25 sorted
run sorted_scn.py 50000 nulls 116 pr 21 sorted
run ts_scn.py regular 1 1 121 main,off 25
run ts_scn.py regular 1 2 122 main,off 25
run ts_scn.py regular 3 0 123 main,off 25
run ts_doc.py regular 1 1 124 main,off 25
run ts_doc.py regular 3 0 125 main,off 25
W=$BUILD_SCRATCH/hunt-validity-docs-ts; J=$BUILD_SCRATCH/verify-9299/jdk
rm -rf $W/run-sa; mkdir -p $W/run-sa
echo "### SumAbsent unfiltered main jdk25"
systemd-run --user --scope -q -p MemoryMax=1200M -p MemorySwapMax=0 taskset -c 6-7 $J/jdk25/bin/java --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Xmx512m -XX:+UseCompactObjectHeaders -cp "$W/cls-sa-main:$W/lib-main-cdb2df25be/*" SumAbsent $W/run-sa/db 2>&1 | grep -v "^WARNING\|Truffle\|polyglot\|JVMCI\|graalvm\|^To disable\|^Execution\|^The following\|^For more\|^\[To redirect\|^\* " | cut -c1-400
rm -rf $W/run-sa
D=.notes/bench/repros/validity-docs-ts-20261006/scripts
for t in main off; do L=lib-main-cdb2df25be; [ $t = off ] && L=lib-official; mkdir -p $W/tmpc-$t; $J/jdk21/bin/javac -nowarn -cp "$W/$L/*" -d $W/tmpc-$t .notes/bench/repros/validity-docs-ts-20261006/src/Hunt.java 2>/dev/null; mv $W/tmpc-$t/Hunt.class $W/cls-$t/Hunt.class.new && mv $W/cls-$t/Hunt.class.new $W/cls-$t/Hunt.class; rmdir $W/tmpc-$t; done
run merge_scn.py 8 4000 50 131 main,off 25 1
run merge_scn.py 10 800 20 132 main,off 25 1
run merge_scn.py 8 4000 50 133 main,off 21 2
for part in native doc; do for b in main off; do
  PK=$W/pkg; [ $b = off ] && PK=$W/pkg-off
  echo "### lane_stack_diff $part $b"
  LSD_PKG=$PK LSD_RUN=$W/run-lane-stack-$b systemd-run --user --scope -q -p MemoryMax=2400M -p MemorySwapMax=0 taskset -c 6-7 uv run --no-config --with duckdb --with numpy --with pandas --with pyarrow --with "jpype1>=1.5.0" python -W ignore -u $D/lane_stack_diff.py $part 2>&1 | grep -v "^WARNING\|INFO\|Truffle\|polyglot\|JVMCI\|graalvm" | cut -c1-400
  rm -rf $W/run-lane-stack-$b
done; done
for b in main off; do
  PK=$W/pkg; [ $b = off ] && PK=$W/pkg-off
  echo "### lane_stack_diff docs (ActiveProcessorCount=12: 11 async writers and buckets, as on the bench host) $b"
  ARCADEDB_JVM_ARGS="-XX:ActiveProcessorCount=12" LSD_PKG=$PK LSD_RUN=$W/run-lane-stack-$b systemd-run --user --scope -q -p MemoryMax=2400M -p MemorySwapMax=0 taskset -c 6-7 uv run --no-config --with duckdb --with numpy --with pandas --with pyarrow --with "jpype1>=1.5.0" python -W ignore -u $D/lane_stack_diff.py docs 2>&1 | grep -v "^WARNING\|INFO\|Truffle\|polyglot\|JVMCI\|graalvm" | cut -c1-400
  rm -rf $W/run-lane-stack-$b
done
run ts_scn.py edge 20 720 141 main,off 25
run ts_scn.py edge 20 720 142 main,off 21
run bigrec_scn.py 60 120 151 main,off 25
run bigrec_scn.py 60 120 152 main,off 21
run sorted_scn.py 50000 111 tpch pr 25 sorted,default
run sorted_scn.py 50000 112 nulls pr 25 sorted,default
run sorted_scn.py 50000 113 edge pr 25 sorted,default
run sorted_scn.py 50000 114 skew pr 25 sorted,default
run sorted_scn.py 300000 115 tpch pr 25 sorted
run sorted_scn.py 50000 116 nulls pr 21 sorted
mkdir -p $W/cls-sa-main $W/cls-sa-off
$J/jdk21/bin/javac -nowarn -cp "$W/lib-main-cdb2df25be/*" -d $W/cls-sa-main $D/../src/SumAbsent.java 2>&1 | grep -v Note
$J/jdk21/bin/javac -nowarn -cp "$W/lib-official/*" -d $W/cls-sa-off $D/../src/SumAbsent.java 2>&1 | grep -v Note
for jdk in 25 21; do for b in main off; do
  L=lib-main-cdb2df25be; [ $b = off ] && L=lib-official
  JO="--add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Xmx512m"; [ $jdk = 25 ] && JO="$JO -XX:+UseCompactObjectHeaders"
  echo "### SumAbsent v2 $b jdk$jdk"
  rm -rf $W/run-sa; mkdir -p $W/run-sa
  systemd-run --user --scope -q -p MemoryMax=1200M -p MemorySwapMax=0 taskset -c 6-7 $J/jdk$jdk/bin/java $JO -cp "$W/cls-sa-$b:$W/$L/*" SumAbsent $W/run-sa/db 2>&1 | sed 's/.*TimeSeries SIMD vector ops enabled//' | grep "^[A-J][0-9]*\.\|^engine\|Exception\|compactAll" | cut -c1-400
done; done
rm -rf $W/run-sa

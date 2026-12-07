#!/usr/bin/env bash
# after batch 5: the SUM/AVG-over-nothing probe on both builds and both JDKs
cd $REPOS/humemai/arcadedb-embedded-python
while [ "$(ps -eo args | grep -c '[b]atch_b5.sh')" -gt 0 ]; do sleep 5; done
W=$BUILD_SCRATCH/hunt-validity-docs-ts; J=$BUILD_SCRATCH/verify-9299/jdk
H=.notes/bench/repros/validity-docs-ts-20261006
mkdir -p $W/cls-sa-main $W/cls-sa-off
$J/jdk21/bin/javac -nowarn -cp "$W/lib-main-cdb2df25be/*" -d $W/cls-sa-main $H/src/SumAbsent.java 2>&1 | grep -v Note
$J/jdk21/bin/javac -nowarn -cp "$W/lib-official/*" -d $W/cls-sa-off $H/src/SumAbsent.java 2>&1 | grep -v Note
for jdk in 25 21; do for b in main off; do
  L=lib-main-cdb2df25be; [ $b = off ] && L=lib-official
  JO="--add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Xmx512m"; [ $jdk = 25 ] && JO="$JO -XX:+UseCompactObjectHeaders"
  echo "### SumAbsent $b jdk$jdk"
  rm -rf $W/run-sa; mkdir -p $W/run-sa
  systemd-run --user --scope -q -p MemoryMax=1200M -p MemorySwapMax=0 taskset -c 6-7 $J/jdk$jdk/bin/java $JO -cp "$W/cls-sa-$b:$W/$L/*" SumAbsent $W/run-sa/db 2>&1 | grep "^[A-J]\.\|^engine\|Exception" | cut -c1-400
done; done
rm -rf $W/run-sa

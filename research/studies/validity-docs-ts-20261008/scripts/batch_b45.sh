#!/usr/bin/env bash
# waits for batch 4, runs the hash/long-key probe on both builds and both JDKs, then batch 5
cd $REPOS/humemai/arcadedb-embedded-python
while [ "$(ps -eo args | grep -c '[b]atch_b4.sh')" -gt 0 ]; do sleep 5; done
W=$BUILD_SCRATCH/hunt-validity-docs-ts; J=$BUILD_SCRATCH/verify-9299/jdk
H=.notes/bench/repros/validity-docs-ts-20261006
mkdir -p $W/cls-probe-main $W/cls-probe-off
$J/jdk21/bin/javac -nowarn -cp "$W/lib-main-cdb2df25be/*" -d $W/cls-probe-main $H/src/HashProbe.java 2>/dev/null
$J/jdk21/bin/javac -nowarn -cp "$W/lib-official/*" -d $W/cls-probe-off $H/src/HashProbe.java 2>/dev/null
for jdk in 25 21; do for b in main off; do
  L=lib-main-cdb2df25be; [ $b = off ] && L=lib-official
  JO="--add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Xmx512m"; [ $jdk = 25 ] && JO="$JO -XX:+UseCompactObjectHeaders"
  echo "### HashProbe $b jdk$jdk"
  rm -rf $W/run-hashprobe; mkdir -p $W/run-hashprobe
  systemd-run --user --scope -q -p MemoryMax=1200M -p MemorySwapMax=0 taskset -c 6-7 $J/jdk$jdk/bin/java $JO -cp "$W/cls-probe-$b:$W/$L/*" HashProbe $W/run-hashprobe/db 2>&1 | grep -v "^WARNING\|INFO\|Truffle\|polyglot\|^\[\|^\*\|JVMCI\|graalvm\|^To disable\|^Execution\|^The following\|^For more" | cut -c1-500
done; done
rm -rf $W/run-hashprobe
mkdir -p $W/cls-tlp-main $W/cls-tlp-off
$J/jdk21/bin/javac -nowarn -cp "$W/lib-main-cdb2df25be/*" -d $W/cls-tlp-main $H/src/TagLimitProbe.java 2>/dev/null
$J/jdk21/bin/javac -nowarn -cp "$W/lib-official/*" -d $W/cls-tlp-off $H/src/TagLimitProbe.java 2>/dev/null
for jdk in 25 21; do for b in main off; do
  L=lib-main-cdb2df25be; [ $b = off ] && L=lib-official
  JO="--add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -Xmx512m"; [ $jdk = 25 ] && JO="$JO -XX:+UseCompactObjectHeaders"
  echo "### TagLimitProbe $b jdk$jdk"
  rm -rf $W/run-tlp; mkdir -p $W/run-tlp
  systemd-run --user --scope -q -p MemoryMax=1200M -p MemorySwapMax=0 taskset -c 6-7 $J/jdk$jdk/bin/java $JO -cp "$W/cls-tlp-$b:$W/$L/*" TagLimitProbe $W/run-tlp 2>&1 | grep "^[0-9]\.\|^engine\|Exception" | cut -c1-500
done; done
rm -rf $W/run-tlp

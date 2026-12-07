#!/usr/bin/env bash
# The Java measurement set (2026-10-04), cores 4-5, one container at a time, balanced profile only.
# A: pin 417314c18 and newest main 98a1fd8134, both JDKs, every op, 6 rounds (round 0 dropped), run twice in
#    ABBA order so a pin/main pair never shares only one position in the sequence.
# B: main with rescoring off (rescoreOversample 0), both JDKs: what the exact rescoring (#8582) costs here.
# C: JFR of the timed loop, JDK 25: the serial engine path and the default (adaptive split) path, pin and main.
cd "$(dirname "$0")"
chk() { p=$(powerprofilesctl get); [ "$p" = balanced ] || { echo "PROFILE $p, stopping"; exit 3; }; }
J() { chk; local out=$1; shift; ERRLINES=30 timeout 3000 ./run.sh "$@" > "out/$out" 2>&1; echo "[$(date -u +%TZ)] $out rc=$?"; }
OPS=idx,serial,bmw,walk,taatcur,count,lane,rid,fixed,taat
for pass in 1 2; do
  if [ $pass = 1 ]; then ORDER="oct 98a1"; else ORDER="98a1 oct"; fi
  for jdk in 25 21; do
    for lib in $ORDER; do
      OUT_TAG=A$pass-$lib-jdk$jdk J A$pass-$lib-jdk$jdk.txt src/SparseHunt.java $lib $jdk 100000 6 $OPS
    done
  done
done
for jdk in 25 21; do
  SPARSE_META=', "rescoreOversample": 0' OUT_TAG=B-98a1-rescore0-jdk$jdk J B-98a1-rescore0-jdk$jdk.txt src/SparseHunt.java 98a1 $jdk 100000 6 idx,serial,bmw,lane
done
for lib in 98a1 oct; do
  OUT_TAG=C-$lib-jdk25 J C-$lib-serial-jdk25.txt src/SparseHunt.java $lib 25 100000 2 fixed serial 4
  OUT_TAG=C-$lib-jdk25 J C-$lib-idx-jdk25.txt src/SparseHunt.java $lib 25 100000 2 fixed idx 4
done
echo ALL-DONE

#!/usr/bin/env bash
# Draft-issue repro: GavCountOom at 300000x10 with -Xmx1400m (expect OutOfMemoryError), -Xmx2000m (expect ok), and 100000x10 with -Xmx500m (ok); the 300000 pair twice.
# Correctness-class run: cores 14-15, nice 19, JDK 25 (and JDK 21 once).
cd "$(dirname "$0")"
for pt in 300000:1400m:2g:25:a 300000:1400m:2g:25:b 300000:2000m:3g:25:a 100000:500m:1g:25:a 300000:1400m:2g:21:a; do
  IFS=: read n x m j t <<<"$pt"
  XMX=$x MEM=$m TMO=900 ./run1.sh 14-15 19 src/GavCountOom.java $j oom-repro/oom-$n-$x-jdk$j-$t @DB@ $n 10
  echo "$(date -Is) done $n $x jdk$j $t"; grep -E "count\(\*\)|QUERY FAILED|paths" oom-repro/oom-$n-$x-jdk$j-$t.txt | cut -c1-220
done

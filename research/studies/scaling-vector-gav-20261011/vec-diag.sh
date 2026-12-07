#!/usr/bin/env bash
# Diagnostics for the reopen-query cliff seen at 1M (reopen p50 46 ms vs 1 ms at 300k). VecLean = the same harness without the 512 MB training array on the heap.
# Variants: default | cache (arcadedb.vectorIndex.searchCacheSize=1000000: no effect) | page (arcadedb.maxPageRAM=1800 MB: the default is a quarter of -Xmx = 625 MB at -Xmx2500m).
# Cores 6-7, -Xmx2500m, container 3g, COSINE. Resumable.
cd "$(dirname "$0")"
for pt in 1000000:page:1 1000000:page:2 1000000:default:2 300000:page:1; do
  IFS=: read n v rep <<<"$pt"; o=diag/veclean-$v-COSINE-$n-rep$rep
  grep -q '^# exit 0' $o.txt 2>/dev/null && continue
  J=""; [ $v = cache ] && J="-Darcadedb.vectorIndex.searchCacheSize=1000000"; [ $v = page ] && J="-Darcadedb.maxPageRAM=1800"
  JVMFLAGS="$J" XMX=2500m MEM=3g TMO=5400 ./run1.sh 6-7 0 src/VecLean.java 25 $o @DB@ COSINE $n 1000 @GT@/gt-COSINE-$n.tsv
  echo "$(date -Is) done $o rc=$?"
done

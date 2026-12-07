#!/usr/bin/env bash
# probe-suite.sh LABEL LIBDIR : untimed-for-claims profile + microbench suite (host JDK, run through quiet_build.sh NEED_GB=6).
# per config: one plain run (us/row by chunk) and one async-profiler itimer run (collapsed stacks, main thread only).
set -u; L=$1; LIB=$2; N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/bucket-freespace-20261022
ASP=$HOME/build-scratch/asprof-dl/x/async-profiler-4.6-linux-x64/lib/libasyncProfiler.so
R=$N/results-$L; mkdir -p "$R"; W=$HOME/build-scratch/freespace-db; : > "$R/summary.txt"
cfg() { # name N pay mode
  local name=$1 n=$2 pay=$3 mode=$4
  rm -rf "$W"; java -Xmx4g -Xms1g -cp "$N/cls:$LIB/*" BucketProbe "$W" "$n" "$pay" "$mode" 2>&1 | grep -E "^BP" | sed "s/^/[$name plain] /" | tee -a "$R/summary.txt"
  rm -rf "$W"; java -Xmx4g -Xms1g -agentpath:$ASP=start,event=itimer,interval=1ms,threads,collapsed,file=$R/$name.collapsed -cp "$N/cls:$LIB/*" BucketProbe "$W" "$n" "$pay" "$mode" 2>&1 | grep -E "^BP" | sed "s/^/[$name prof ] /" >> "$R/summary.txt"
  python3 -I "$N/share.py" "$R/$name.collapsed" | sed "s/^/[$name] /" | tee -a "$R/summary.txt"
  rm -rf "$W"
}
cfg tiny-1M      1000000 0    fresh
cfg p1000-500k    500000 30   fresh
cfg p100-300k     300000 600  fresh
cfg p10-100k      100000 6400 fresh
cfg tiny-del-1M  1000000 0    delete
cfg p100-del-300k 300000 600  delete
echo SUITE-DONE >> "$R/summary.txt"

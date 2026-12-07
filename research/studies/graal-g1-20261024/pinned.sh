#!/usr/bin/env bash
# pinned.sh: Serial vs G1 again with the ArcadeDB config held equal (2026-10-26). The first probe ran each GC with its default heap, and ArcadeDB
# sizes its page cache from Runtime.maxMemory() when arcadedb.maxPageRAM is unset (maxMemory / 4): Serial reported 3.20 GB -> 819 MB of cache,
# the G1 port 1.00 GB -> 256 MB. So the first table compared GCs AND page caches. Two configs here, same images/load/limits as probe.sh:
#   pc256: each GC's default heap, -Darcadedb.maxPageRAM=256 on both (the cache G1 got by default)
#   x3276: -Xms3276m -Xmx3276m (Serial's default max, 80% of 4 GiB; -Xms added 2026-10-27 at simonis' request on graal#12237: same -Xms/-Xmx for every collector) and -Darcadedb.maxPageRAM=819 on both (the cache Serial got by default)
# 3 runs per GC per config, order S G G S S G. Runs heap_run.py directly: the MEASURE-QUEUE line holds the measure lock (no nested quiet_build).
# Writes out/pinned/*.{out,log} and out/pinned/table.md (table.py). Ends with "G1-PINNED-DONE rc=N". REMOVE WHEN: the result is in the README.
set -u; A=$(cd "$(dirname "$0")" && pwd); H=$A/../native-server-heap-20261023; O=$A/out/pinned; mkdir -p "$O"; T=$O/table.md
export CACHE=$HOME/build-scratch/nsh-cache-3m N_VEC=1000 N_SQL=20000 CHUNK=20000 MEM=4g CPUS=10,11 SRVAB_OWNER=$$ N_ITEM=3000000
GC="-XX:+PrintGC -XX:+VerboseGC"; rc=0
for cfg in pc256 x3276; do
  case $cfg in pc256) X="-Darcadedb.maxPageRAM=256" ;; x3276) X="-Xms3276m -Xmx3276m -Darcadedb.maxPageRAM=819" ;; esac
  i=0
  for arm in serial g1 g1 serial serial g1; do
    i=$((i + 1)); label=$cfg-$arm-$i
    REF_NATIVE=arcadedb:g1probe-$arm EXTRA="$GC $X" OUT=$O python3 -I "$H/heap_run.py" N "$label" > "$O/$label.out" 2>&1 || { echo "FAIL $label rc=$?"; rc=1; }
    grep -q '^CHECK ok write' "$O/$label.out" || { echo "FAIL $label: no CHECK ok write"; rc=1; }
  done
done
for cfg in pc256 x3276; do
  runs=$(for i in 1 2 3 4 5 6; do f=$(ls "$O"/$cfg-*-$i.out); b=$(basename "$f" .out); printf '%s:%s,' "$b" "$i"; done)
  { echo "## $cfg"; PAGE_MB=$([ $cfg = pc256 ] && echo 256 || echo 819) python3 -I "$A/table.py" "$O" "${runs%,}"; echo; } >> "$T" 2>&1 || rc=1
done
cat "$T"; echo "G1-PINNED-DONE rc=$rc"; exit $rc

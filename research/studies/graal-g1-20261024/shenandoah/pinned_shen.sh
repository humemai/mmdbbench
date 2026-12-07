#!/usr/bin/env bash
# pinned_shen.sh: Serial vs G1 vs Shenandoah with the ArcadeDB config held equal (oracle/graal#12237, simonis' request). Same as ../pinned.sh (same images for
# Serial and G1, same load, limits and two configs), plus the Shenandoah image arcadedb:g1probe-shenandoah from probe_build.sh:
#   pc256: each GC's default heap, -Darcadedb.maxPageRAM=256 on all three
#   x3276: -Xms3276m -Xmx3276m (Serial's default max, 80% of 4 GiB; same -Xms/-Xmx for every collector, simonis on graal#12237) and -Darcadedb.maxPageRAM=819 on all three
# 3 runs per GC per config, order S G Sh Sh G S S G Sh (9 runs per config, 18 in all; ~45 min at ~2.5 min per run, measured for pinned.sh as ~30 min for 12 runs).
# Runs heap_run.py directly: the MEASURE-QUEUE line holds the measure lock (no nested quiet_build).
# Writes out/pinned-shen/*.{out,log} and out/pinned-shen/table.md (../table.py). Ends with "SHEN-PINNED-DONE rc=N". REMOVE WHEN: the result is in the README.
set -u; A=$(cd "$(dirname "$0")" && pwd); P=$(cd "$A/.." && pwd); H=$P/../native-server-heap-20261023; O=$P/out/pinned-shen; mkdir -p "$O"; T=$O/table.md
done_() { echo "SHEN-PINNED-DONE rc=$1"; exit "$1"; }
for arm in serial g1 shenandoah; do docker image inspect "arcadedb:g1probe-$arm" > /dev/null 2>&1 || { echo "FAIL: image arcadedb:g1probe-$arm is missing (run the probe build lines first)"; done_ 2; }; done
[ -f "$H/heap_run.py" ] && [ -f "$P/table.py" ] && [ -f "$A/shen_parse.py" ] || { echo "FAIL: heap_run.py, table.py or shen_parse.py missing"; done_ 2; }
python3 -I "$A/shen_parse.py" --selftest || { echo "FAIL: shen_parse selftest"; done_ 2; }
export CACHE=$HOME/build-scratch/nsh-cache-3m N_VEC=1000 N_SQL=20000 CHUNK=20000 MEM=4g CPUS=10,11 SRVAB_OWNER=$$ N_ITEM=3000000
GC="-XX:+PrintGC -XX:+VerboseGC"; rc=0; : > "$T"
for cfg in pc256 x3276; do
  case $cfg in pc256) X="-Darcadedb.maxPageRAM=256" ;; x3276) X="-Xms3276m -Xmx3276m -Darcadedb.maxPageRAM=819" ;; esac
  i=0
  for arm in serial g1 shen shen g1 serial serial g1 shen; do
    i=$((i + 1)); label=$cfg-$arm-$i
    case $arm in serial) img=arcadedb:g1probe-serial ;; g1) img=arcadedb:g1probe-g1 ;; shen) img=arcadedb:g1probe-shenandoah ;; esac
    REF_NATIVE=$img EXTRA="$GC $X" OUT=$O python3 -I "$H/heap_run.py" N "$label" > "$O/$label.out" 2>&1 || { echo "FAIL $label rc=$?"; rc=1; }
    grep -q '^CHECK ok write' "$O/$label.out" || { echo "FAIL $label: no CHECK ok write"; rc=1; }
    if [ $arm = shen ]; then grep -q 'Pause Init Mark' "$O/$label.log" 2> /dev/null || { echo "FAIL $label: no Shenandoah GC cycle in the log (format changed? run shen_parse.py on it)"; rc=1; }; fi
  done
done
for cfg in pc256 x3276; do
  runs=$(for i in 1 2 3 4 5 6 7 8 9; do f=$(ls "$O"/$cfg-*-$i.out); b=$(basename "$f" .out); printf '%s:%s,' "$b" "$i"; done)
  { echo "## $cfg"; PAGE_MB=$([ $cfg = pc256 ] && echo 256 || echo 819) python3 -I "$P/table.py" "$O" "${runs%,}"; echo; } >> "$T" 2>&1 || rc=1
done
cat "$T"; done_ $rc

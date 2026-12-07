#!/usr/bin/env bash
# REMOVE WHEN: the openj9-ab-laptop study is finished. mkcache.sh: create the OpenJ9 shared class cache ONCE (untimed warm-up of arm B: each of the five workloads once, writable, -Xscmx200m), record its Child of run_ab.sh, which takes the shared timed lock (night_take) before the cache step.
# size, then verify it with the timed (readonly) options in a cold process. CPUS (default 6,7). Writes $SCC_DIR/creation.txt. Exit 1 if the cache is not usable. Needs the study's trees (prep.sh).
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; export CPUS=${CPUS:-6,7}; rm -rf "$SCC_DIR"; mkdir -p "$SCC_DIR" "$BASE/work"; C=$SCC_DIR/creation.txt; : > "$C"; rc=0
s0=$(date +%s.%N)
for WL in $WORKLOADS; do
  prog=probe.py; args=$WL; [ "$WL" = vec ] && { prog=vec.py; args=; }
  s=$(date +%s.%N); ARCADEDB_JVM_ARGS="$SCC_WARM_ARGS" "$H/py.sh" B $prog $args > "$SCC_DIR/warm-$WL.log" 2>&1
  echo "warm $WL rc=$? wall_s $(python3 -c "print(round($(date +%s.%N)-$s,1))") results $(grep -a -c '^RESULT ' "$SCC_DIR/warm-$WL.log") CHECK_ok $(grep -a -c "^CHECK ok" "$SCC_DIR/warm-$WL.log")" | tee -a "$C"
  grep -a -q "^CHECK ok $WL" "$SCC_DIR/warm-$WL.log" || rc=1
  grep -a -q "Eclipse_OpenJ9_VM" "$SCC_DIR/warm-$WL.log" || rc=1
done
echo "warm-up total_wall_s $(python3 -c "print(round($(date +%s.%N)-$s0,1))")" | tee -a "$C"
ls -l "$SCC_DIR" | tee -a "$C"; echo "cache_file apparent_bytes $(du -sb --apparent-size "$SCC_DIR"/C290* 2>/dev/null | cut -f1) (the -Xscmx200m size cap; the file is sparse) disk_bytes $(du -sb "$SCC_DIR"/C290* 2>/dev/null | cut -f1)" | tee -a "$C"
"$SEMERU_JDK/bin/java" "-Xshareclasses:cacheDir=$SCC_DIR,name=arcadedb,printStats" -version 2>&1 | grep -a -v "^openjdk\|^IBM\|^Eclipse" | tee -a "$C"
ARCADEDB_JVM_ARGS="$SCC_RUN_ARGS" "$H/py.sh" B probe.py cold > "$SCC_DIR/verify.log" 2>&1
grep -a -q "^CHECK ok cold" "$SCC_DIR/verify.log" && ! grep -a -q "JVMJ9VM" "$SCC_DIR/verify.log" && echo "verify ok (readonly cache, cold process)" | tee -a "$C" || { echo "verify FAILED (see verify.log)" | tee -a "$C"; rc=1; }
exit $rc

#!/usr/bin/env bash
# REMOVE WHEN: the jvm-aot-ab study is finished. mini_mkcache.sh: port of mkcache.sh. (Re)create the two AOT caches in $CACHE_DIR on mini with -XX:AOTCacheOutput, time the creation run, verify each with -XX:AOTMode=on. CPUS = the lane (set by the driver).
. "$(dirname "$0")/mini_env.sh"; CPUS=${CPUS:?CPUS (the lane) must be set}; mkdir -p "$CACHE_DIR"; : > "$CACHE_DIR/creation.txt"; rc=0
for N in broad tiny; do
  C=$CACHE_DIR/$N.aot; rm -f "$C"; s=$(date +%s.%N)
  ARCADEDB_JVM_ARGS="-XX:AOTCacheOutput=$C" taskset -c $CPUS nice -n 0 "$H/mini_py.sh" train_$N.py > "$CACHE_DIR/create-$N.log" 2>&1
  e=$(date +%s.%N); echo "$N create_wall_s $(python3 -I -c "print(round($e-$s,1))") size_mb $(du -m "$C" 2>/dev/null | cut -f1) rc_file=$([ -s "$C" ] && echo ok || echo MISSING)" | tee -a "$CACHE_DIR/creation.txt"
  ARCADEDB_JVM_ARGS="-XX:AOTCache=$C -XX:AOTMode=on" taskset -c $CPUS nice -n 0 "$H/mini_py.sh" probe.py > "$CACHE_DIR/verify-$N.log" 2>&1
  grep -a -q "CHECK ok" "$CACHE_DIR/verify-$N.log" && echo "$N verify ok" | tee -a "$CACHE_DIR/creation.txt" || { echo "$N verify FAILED (see verify-$N.log)" | tee -a "$CACHE_DIR/creation.txt"; rc=1; }
done
exit $rc

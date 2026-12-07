#!/usr/bin/env bash
# Runs INSIDE the container (image nik-pgc-build). (1) extracts the checksummed NIK tarball (mounted read-only at /dl) into /work/nik as data, (2) records its version
# and licence-file hashes, (3) smoke-tests --gc=serial and --gc=parallel (HelloWorld GC loop, 256 MB heap): the parallel binary must start, print pause lines and the
# '[Number of ParallelGC threads: N]' line; also records what thread count the default picks when pinned to two cores. Idempotent: stamp files in /work/out.
set -euo pipefail
W=/work; O=$W/out; mkdir -p $O; cd $W
step() { echo "$1" > $O/last_step; echo "=== [$(date -Is)] $1"; }
stamp() { [ -e "$O/$1.ok" ]; }; ok() { date -Is > "$O/$1.ok"; }

step extract-nik
if ! stamp nik; then
  rm -rf $W/nik; mkdir -p $W/nik
  tar xzf /dl/nik.tar.gz -C $W/nik --strip-components=1 --no-same-owner
  ok nik
fi
GH=$W/nik; echo "$GH" > $O/graalvm_home
cp $GH/release $O/nik-release.txt; sha256sum $GH/LICENSE.txt $GH/LICENSE_NATIVEIMAGE.txt $GH/LICENSE > $O/nik-licence.sha256
$GH/bin/java -version 2>&1 | head -3 | tee $O/nik-java.version
$GH/bin/native-image --version | tee $O/native-image.version

step smoke
if ! stamp smoke; then
  rm -rf $W/smoke; mkdir -p $W/smoke && cd $W/smoke
  cat > GcLoop.java <<'JEOF'
public class GcLoop {
  static Object[] keep = new Object[200_000];
  public static void main(String[] a) {
    long t = System.nanoTime(); int k = 0;
    for (int i = 0; i < 40_000_000; i++) { keep[k++ % keep.length] = new long[8]; }   // every object escapes (a conditional store let the compiler remove most allocations: 1 GC in the first try)
    System.out.println("GcLoop done ms=" + (System.nanoTime() - t) / 1_000_000);
  }
}
JEOF
  $GH/bin/javac GcLoop.java
  $GH/bin/native-image --no-fallback --gc=serial -o gcloop-serial GcLoop 2>&1 | tail -3
  $GH/bin/native-image --no-fallback --gc=parallel -o gcloop-parallel GcLoop 2>&1 | tail -3
  GC="-Xmx256m -XX:+PrintGC -XX:+VerboseGC"
  for g in serial parallel; do echo "--- run $g (all cores of the container)"; ./gcloop-$g $GC > run-$g.log 2>&1 || { echo "ERROR: $g run failed"; tail -5 run-$g.log; exit 5; }; grep -E "Number of ParallelGC|GcLoop done" run-$g.log; python3 -I /scripts/pause_stats.py run-$g.log; done
  echo "--- run parallel pinned to cores 10,11 (default thread count)"; taskset -c 10,11 ./gcloop-parallel $GC > run-parallel-taskset.log 2>&1; grep -E "Number of ParallelGC|GcLoop done" run-parallel-taskset.log
  echo "--- run parallel -XX:ParallelGCThreads=2"; ./gcloop-parallel $GC -XX:ParallelGCThreads=2 > run-parallel-t2.log 2>&1; grep -E "Number of ParallelGC|GcLoop done" run-parallel-t2.log
  grep -q "Number of ParallelGC threads" run-parallel.log || { echo "ERROR: no ParallelGC thread line in the parallel log (is --gc=parallel really in this build?)"; head -20 run-parallel.log; exit 6; }
  python3 -I /scripts/pause_stats.py run-parallel.log | grep -q pause_incremental_ms || { echo "ERROR: no parsable young pause line in the parallel log"; grep -i "GC" run-parallel.log | head -10; exit 7; }
  cp run-*.log $O/ 2>/dev/null || true; ok smoke
fi
step done
echo "inner done"

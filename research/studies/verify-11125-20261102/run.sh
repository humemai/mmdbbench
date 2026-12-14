#!/usr/bin/env bash
# run.sh ARM   (ARM = base | head; the commits are in shas.sh): Verify11125 on JDK 21 and on JDK 25 against the engine jars of that commit
# (~/build-scratch/jars-<sha10>/arcadedb-lib, made by jars.sh). Docker eclipse-temurin:JDK-jdk, cores $CPUS (default 8,9), -m 6g, -Xmx1g (timer, shape) and -Xmx3g (page cache),
# javac and java in the same container (inner.sh). MEASURE 0: correctness and a memory figure (page cache MiB), no timings.
# Env: N (default 50000), DIM (768), NQ (2000), REPS (3 page-cache repetitions per mode, one fresh JVM each; the build is done once per ARM and JDK).
# Output: ~/build-scratch/verify-11125-20261102/ARM-SHA10-jdkJ-{timer,shape,rid}.{log,txt} (txt = the CHECK/OBS/RESULT lines), ARM-SHA10.buildinfo.
# Exit 1 when the jars are not this commit, or a step has no RESULT line (compile error, crash).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/shas.sh"
arm=${1:?usage: run.sh base|head}
case "$arm" in base) full=$BASE;; head) full=$HEAD;; *) echo "unknown arm $arm" >&2; exit 2;; esac
s=${full:0:10}; J=$HOME/build-scratch/jars-$s; O=$HOME/build-scratch/verify-11125-20261102; CPUS=${CPUS:-8,9}
N=${N:-50000}; DIM=${DIM:-768}; NQ=${NQ:-2000}; REPS=${REPS:-3}
mkdir -p "$O"
grep -q "$full" "$J/BUILD-INFO.txt" 2>/dev/null || { echo "$J does not hold $full: run jars.sh first" >&2; exit 1; }
[ -d "$J/arcadedb-lib" ] || { echo "$J/arcadedb-lib missing" >&2; exit 1; }
cp "$J/BUILD-INFO.txt" "$O/$arm-$s.buildinfo"
rc=0
for jdk in 21 25; do
  T=$arm-$s-jdk$jdk
  cname=v11125-$arm-jdk$jdk
  rm -f "$O/$T"-*.log "$O/$T"-*.txt
  timeout 3000 docker run --rm --name "$cname" --user "$(id -u):$(id -g)" --cpuset-cpus "$CPUS" -m 6g -v "$J/arcadedb-lib:/jars:ro" -v "$H:/w:ro" -v "$O:/out" -w /tmp \
    -e ARM="$arm" -e S="$s" -e JDK="$jdk" -e N="$N" -e DIM="$DIM" -e NQ="$NQ" -e REPS="$REPS" "eclipse-temurin:${jdk}-jdk" bash /w/inner.sh > "$O/$T-container.log" 2>&1
  [ $? -eq 124 ] && docker rm -f -v "$cname" > /dev/null 2>&1
  [ -s "$O/$T-javac.log" ] && { echo "javac failed $T"; tail -n 20 "$O/$T-container.log"; rc=1; continue; }
  # one .log and one .txt per check; rid = build + REPS x (api, sql-rid) in order
  cat "$O/$T-rid-0.log" > "$O/$T-rid.log" 2>/dev/null
  for rep in $(seq 1 "$REPS"); do cat "$O/$T-rid-${rep}a.log" "$O/$T-rid-${rep}b.log" >> "$O/$T-rid.log" 2>/dev/null; done
  for chk in timer shape rid; do
    grep -aoE "(CHECK|OBS|RESULT) .*" "$O/$T-$chk.log" > "$O/$T-$chk.txt"   # engine log lines end without a newline, so a marker can follow one on the same line
  done
  [ "$(grep -ac '^RESULT fails=' "$O/$T-timer.txt")" = 1 ] || { echo "empty run $T timer"; tail -n 20 "$O/$T-timer.log"; rc=1; }
  [ "$(grep -ac '^RESULT fails=' "$O/$T-shape.txt")" = 1 ] || { echo "empty run $T shape"; tail -n 20 "$O/$T-shape.log"; rc=1; }
  [ "$(grep -ac '^RESULT fails=0 ' "$O/$T-rid.txt")" = $((1 + 2 * REPS)) ] || { echo "incomplete run $T rid (want $((1 + 2 * REPS)) RESULT fails=0 lines)"; tail -n 20 "$O/$T-rid.log"; rc=1; }
done
exit $rc

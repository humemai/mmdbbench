#!/usr/bin/env bash
# run.sh: ExplicitBuildBlocksSearch on JDK 21 and on JDK 25 against the engine jars of upstream main 195354fd74 (CI-built, ~/build-scratch/jars-195354fd74/arcadedb-lib).
# Docker eclipse-temurin:JDK-jdk, cores $CPUS (default 14,15; never the timed cores 6,7), -m 4g, -Xmx2g, javac and java in the same container (inner.sh). MEASURE 1: it reports seconds.
# Env: N (default 20000), DIM (128), CPUS, SHA (the commit the jars must be).
# Output: ~/build-scratch/vector-explicit-build-blocks-search-20261102/jdkJ.log (raw), jdkJ.txt (the CHECK/OBS/RESULT lines), jdkJ-container.log, buildinfo.
# Exit 1 when the jars are not this commit, or a JDK has no single "RESULT fails=" line (compile error, crash, hang). Exit 0 whatever fails=N is: a CHECK FAIL is the observation.
set -u
H=$(cd "$(dirname "$0")" && pwd)
SHA=${SHA:-195354fd74528a9bf874cda6d79bb015ab703a60}
# 2026-11-02: REOPEN=1 (close and reopen the database after the first build, dir name suffix -r1), SEARCH (api|sql) and JDKS (default '21 25') added; a run other than the first (main, api) writes to O/<sha10>-<search>/
SEARCH=${SEARCH:-api}; JDKS=${JDKS:-21 25}; SETTINGS=${SETTINGS:-default}; REOPEN=${REOPEN:-0}
J=$HOME/build-scratch/jars-${SHA:0:10}; O=$HOME/build-scratch/vector-explicit-build-blocks-search-20261102/${SHA:0:10}-$SEARCH-$SETTINGS-r$REOPEN${REP:+-rep$REP}${NO_WRITES:+-nw$NO_WRITES}; CPUS=${CPUS:-14,15}
N=${N:-20000}; DIM=${DIM:-128}
case $CPUS in 6,7|6|7) echo "run.sh: never on the timed cores 6,7" >&2; exit 4;; esac
mkdir -p "$O" || exit 1
grep -q "$SHA" "$J/BUILD-INFO.txt" 2>/dev/null || { echo "$J does not hold $SHA" >&2; exit 1; }
[ -d "$J/arcadedb-lib" ] || { echo "$J/arcadedb-lib missing" >&2; exit 1; }
cp "$J/BUILD-INFO.txt" "$O/buildinfo"
rc=0
for jdk in $JDKS; do
  T=jdk$jdk
  cname=vexpl-block-jdk$jdk
  rm -f "$O/$T".log "$O/$T".txt "$O/$T"-javac.log "$O/$T"-container.log
  timeout 1800 docker run --rm --name "$cname" --user "$(id -u):$(id -g)" --cpuset-cpus "$CPUS" -m 4g -v "$J/arcadedb-lib:/jars:ro" -v "$H:/w:ro" -v "$O:/out" -w /tmp \
    -e JDK="$jdk" -e N="$N" -e DIM="$DIM" -e SEARCH="$SEARCH" -e SETTINGS="$SETTINGS" -e SKIP_ASYNC="${SKIP_ASYNC:-0}" -e NO_WRITES="${NO_WRITES:-0}" -e REOPEN="$REOPEN" "eclipse-temurin:${jdk}-jdk" bash /w/inner.sh > "$O/$T-container.log" 2>&1
  [ $? -eq 124 ] && docker rm -f -v "$cname" > /dev/null 2>&1
  [ -s "$O/$T-javac.log" ] && { echo "javac failed $T"; tail -n 20 "$O/$T-javac.log"; rc=1; continue; }
  grep -aoE "(CHECK|OBS|RESULT) .*" "$O/$T.log" > "$O/$T.txt"   # engine log lines end without a newline, so a marker can follow one on the same line
  [ "$(grep -ac '^RESULT fails=' "$O/$T.txt")" = 1 ] && [ "$(grep -ac '^RESULT engine ' "$O/$T.txt")" = 1 ] || { echo "empty run $T"; tail -n 20 "$O/$T.log"; rc=1; }
done
exit $rc

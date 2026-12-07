#!/usr/bin/env bash
# shape_only.sh (2026-11-02 diagnosis of S3, which failed identically on base and head with no detail): the shape step alone, both arms, JDK 21 and 25,
# with the per-row OBS [S3] lines. Writes ARM-SHA10-jdkJ-shape2.{log,txt} next to the main results and leaves those untouched. Queue: MEASURE 1, cores 14,15.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/shas.sh"
O=$HOME/build-scratch/verify-11125-20261102; CPUS=${CPUS:-14,15}; rc=0
# ARMS (default 'base head'); arm rel = 26.10.2 e5040d0339 (added 16:0x: was @type over expanded vectorNeighbors rows null before 26.11.1 too?). Its jars came from
# verify-11007 (release jar, no BUILD-INFO.txt), so it is checked by the engine jar's sha256 against verify-11007's jars.sha line for arm A.
for arm in ${ARMS:-base head}; do
  case $arm in base) full=$BASE;; head) full=$HEAD;; rel) full=e5040d03399113b4f12081692f556160a7a9f696;; *) echo "unknown arm $arm" >&2; rc=1; continue;; esac
  s=${full:0:10}; J=$HOME/build-scratch/jars-$s
  if [ $arm = rel ]; then want=$(awk '$2=="A" && $3=="e5040d0339" {print $1}' "$H/../verify-11007-20261102/jars.sha"); got=$(sha256sum "$J"/arcadedb-lib/arcadedb-engine-26.10.2.jar 2>/dev/null | cut -c1-64)
    [ -n "$want" ] && [ "$want" = "$got" ] || { echo "$J: engine jar sha256 '$got' is not verify-11007's '$want'" >&2; rc=1; continue; }
  else grep -q "$full" "$J/BUILD-INFO.txt" 2>/dev/null || { echo "$J does not hold $full" >&2; rc=1; continue; }; fi
  for jdk in 21 25; do
    T=$arm-$s-jdk$jdk
    timeout 900 docker run --rm --name "v11125s-$arm-jdk$jdk" --user "$(id -u):$(id -g)" --cpuset-cpus "$CPUS" -m 2g -v "$J/arcadedb-lib:/jars:ro" -v "$H:/w:ro" -w /tmp \
      "eclipse-temurin:${jdk}-jdk" bash -c "mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c /w/Verify11125.java && java -Xmx1g --add-modules jdk.incubator.vector -cp '/jars/*:/tmp/c' Verify11125 shape /tmp/db-shape" > "$O/$T-shape2.log" 2>&1
    grep -aoE "(CHECK|OBS|RESULT) .*" "$O/$T-shape2.log" > "$O/$T-shape2.txt"
    [ "$(grep -ac '^RESULT fails=' "$O/$T-shape2.txt")" = 1 ] || { echo "empty run $T shape2"; tail -n 20 "$O/$T-shape2.log"; rc=1; }
  done
done
exit $rc

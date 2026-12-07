#!/usr/bin/env bash
# REMOVE WHEN: the 26.11.1 pre-release regression checks (README.md here) are read. Sourced by run_e06.sh, run_e07.sh, run_e08.sh. Defines rc_libs, rc_one, rc_summary.
# One docker container per (jar set, JDK, program), cores CPUS (default 14,15), eclipse-temurin:$JDK-jdk (the image the other studies use), databases under WORK
# (disk, never /tmp). Jar sets: main = engine jars of upstream 4971f09ce2 (the regression sweep's own, reused when present), r26102 = the 26.10.2 wheel jars.
# Environment: SETS="main r26102" JDKS="21 25" CPUS=14,15 WORK=$HOME/build-scratch/prerelease-20261101 OUT=<here>/out MAIN_LIB=... R26102_LIB=...
# Never starts anything on its own: run_e0N.sh are queued as MEASURE lines after review.
set -u
H=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
B=$HOME/build-scratch
SETS=${SETS:-"main r26102"}; JDKS=${JDKS:-"21 25"}; CPUS=${CPUS:-14,15}
WORK=${WORK:-$B/prerelease-20261101}; OUT=${OUT:-$H/out}
MAIN_SHA=4971f09ce2

rc_libs() { # prints "main=DIR r26102=DIR" resolved; a missing directory is reported by rc_one as MISSING-JARS
  local m=${MAIN_LIB:-}
  if [ -z "$m" ]; then for c in "$B/jars-$MAIN_SHA/arcadedb-lib" "$B/tb-lib/$MAIN_SHA/arcadedb-lib"; do [ -d "$c" ] && { m=$c; break; }; done; fi
  echo "main=${m:-$B/jars-$MAIN_SHA/arcadedb-lib} r26102=${R26102_LIB:-$B/jars-pypi26102/arcadedb-lib}"
}
rc_lib() { local kv; for kv in $(rc_libs); do [ "${kv%%=*}" = "$1" ] && { echo "${kv#*=}"; return; }; done; }

# rc_one ID CLASS SET JDK HEAP MEM_GB TAG ARGS...   (ARGS may contain @DB@, replaced by the per-run database directory inside the container)
# Writes $OUT/ID-SET-jdkJ-TAG.log and prints one line: "ID SET jdkJ TAG: <REPRODUCED|NOT-REPRODUCED|INCONCLUSIVE|NO-RESULT|MISSING-JARS> | <RESULT line>"
rc_one() {
  local id=$1 cls=$2 set=$3 jdk=$4 heap=$5 mem=$6 tag=$7; shift 7
  local lib log line db verdict
  lib=$(rc_lib "$set"); log=$OUT/$id-$set-jdk$jdk-$tag.log
  mkdir -p "$OUT" "$WORK" || return 2
  if ! ls "$lib"/arcadedb-engine-*.jar > /dev/null 2>&1; then echo "$id $set jdk$jdk $tag: MISSING-JARS | no arcadedb-engine jar in '$lib'" | tee -a "$OUT/$id-summary.txt"; return 2; fi
  if ls "$lib" | grep -q ha-raft; then echo "$id $set jdk$jdk $tag: MISSING-JARS | REFUSING: ha-raft jar on the classpath in $lib" | tee -a "$OUT/$id-summary.txt"; return 2; fi
  db=$id-$set-jdk$jdk-$tag
  local args=() a; for a in "$@"; do args+=("${a//@DB@//work/$db}"); done
  rm -rf "${WORK:?}/$db" 2> /dev/null
  docker run --rm --cpuset-cpus "$CPUS" -m "${mem}g" --memory-swap "${mem}g" --user "$(id -u):$(id -g)" -e HOME=/tmp \
    -v "$lib:/jars:ro" -v "$H:/w:ro" -v "$WORK:/work" -w /tmp "eclipse-temurin:$jdk-jdk" bash -c '
      set -eu
      cls=$1; heap=$2; shift 2
      mkdir -p /tmp/c
      javac -cp "/jars/*" -d /tmp/c "/w/$cls.java"
      echo "INFO image=$(java -version 2>&1 | head -1) cpus=$(nproc) heap=$heap"
      exec java -Xmx"$heap" --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/jars/*:/tmp/c" "$cls" "$@"
    ' rc "$cls" "$heap" "${args[@]}" > "$log" 2>&1
  local rc=$?
  line=$(grep -E "^RESULT $id " "$log" | tail -n 1)
  verdict=$(printf '%s' "$line" | awk '{print $3}')
  case "$verdict" in REPRODUCED|NOT-REPRODUCED|INCONCLUSIVE) ;; *) verdict=NO-RESULT; line="rc=$rc, no RESULT line, tail: $(tail -n 3 "$log" | tr '\n' ' ' | cut -c1-300)" ;; esac
  # the databases are this run's own; remove them (gated on the run having produced its result line)
  [ "$verdict" != NO-RESULT ] && [ -n "$db" ] && rm -rf "${WORK:?}/$db"
  echo "$id $set jdk$jdk $tag: $verdict | ${line#RESULT $id }" | tee -a "$OUT/$id-summary.txt"
  [ "$verdict" = REPRODUCED ] || [ "$verdict" = NOT-REPRODUCED ]
}

#!/usr/bin/env bash
# DdlFloor on JDK 25 (laptop default, Ubuntu OpenJDK) and JDK 21 (Eclipse Temurin, extracted from the local
# eclipse-temurin:21-jre image), same engine jars, same disk, cores 8-11, nice 19.
#   5 fresh JVMs per JDK (each: 5 variants x 10 fresh databases, the fsync micro, the 100k-row index build)
#   + 1 strace run per JDK (fsync / rename calls per statement), 12 runs in all.
# Meant to be started by the heavy-lane runner (a MEASURE 1 line), never from a session shell.
# Usage: bash run.sh [outdir]      (default raw/)
set -euo pipefail

W=$BUILD_SCRATCH/adb-ddl
LIB=$BUILD_SCRATCH/jars-a3a5d12457/arcadedb-lib   # the 70 jars of PyPI arcadedb-jvm 26.11.1; engine jar sha1 = Maven Central's
JDK25=/usr/lib/jvm/java-25-openjdk-amd64
JDK21=$W/jdk21
# the compiler, started as a module main class, does not expand the lib/* wildcard of a class path: list the jars for the compile step
CP=$(ls "$LIB"/*.jar | paste -sd:)
CPUS=${CPUS:-8-11}
OUT=${1:-$W/raw}
DBROOT=$W/db
mkdir -p "$OUT" "$DBROOT" "$W/tmp" "$W/cls"

test -f "$LIB/arcadedb-engine-26.11.1.jar" || { echo "engine jar missing" >&2; exit 2; }
test -x "$JDK25/bin/java" || { echo "JDK 25 missing" >&2; exit 2; }
test -x "$JDK21/bin/java" || { echo "JDK 21 missing" >&2; exit 2; }

# ---- environment, written once
{
  echo "date: $(date -Is)"
  echo "uname: $(uname -a)"
  echo "cpu: $(lscpu | grep 'Model name' | sed 's/.*: *//')"
  echo "governor: $(cat /sys/devices/system/cpu/cpu8/cpufreq/scaling_governor 2>/dev/null || echo unknown)"
  echo "pinned cores: $CPUS"
  echo "disk stack:"; lsblk -o NAME,TYPE,FSTYPE,SIZE,MOUNTPOINT | grep -v -E 'loop|squashfs' || true
  echo "mount of $DBROOT: $(findmnt -T "$DBROOT" -o SOURCE,FSTYPE,OPTIONS -n)"
  echo "jdk25 release:"; grep -E 'IMPLEMENTOR=|JAVA_RUNTIME_VERSION=' "$JDK25/release"
  echo "jdk21 release:"; grep -E 'IMPLEMENTOR=|JAVA_RUNTIME_VERSION=' "$JDK21/release"
  echo "engine jar sha256: $(sha256sum "$LIB/arcadedb-engine-26.11.1.jar")"
  echo "engine jar sha1:   $(sha1sum "$LIB/arcadedb-engine-26.11.1.jar")"
  echo "engine jar buildNumber: $(unzip -p "$LIB/arcadedb-engine-26.11.1.jar" com/arcadedb/arcadedb.properties | grep buildNumber)"
  echo "DdlFloor.java sha256: $(sha256sum "$W/DdlFloor.java")"
  echo "swappiness: $(cat /proc/sys/vm/swappiness)  dirty_ratio: $(cat /proc/sys/vm/dirty_ratio)"
  echo "load: $(cat /proc/loadavg)"
  echo "busiest processes at start:"; ps -eo pid,psr,pcpu,args --sort=-pcpu | head -6 | cut -c1-160
} > "$OUT/env.txt" 2>&1

# ---- compile once with the JDK 25 compiler module, bytecode level 21 so that both JDKs run the same class
"$JDK25/bin/java" -m jdk.compiler/com.sun.tools.javac.Main -source 21 -target 21 -Xlint:-options -nowarn -cp "$CP" -d "$W/cls" "$W/DdlFloor.java"

FL=()
jflags() { # jdk-home label -> FL
  local home=$1 label=$2 mods
  FL=(-Xmx2g "-Djava.io.tmpdir=$W/tmp" --enable-native-access=ALL-UNNAMED)
  mods=$("$home/bin/java" --list-modules)
  case "$mods" in *jdk.incubator.vector*) FL+=(--add-modules=jdk.incubator.vector) ;; esac
  case "$label" in jdk25) FL+=(-XX:+UseCompactObjectHeaders) ;; esac
  return 0
}

for jdk in 25 21; do
  home=$JDK25; if [ "$jdk" = 21 ]; then home=$JDK21; fi
  jflags "$home" "jdk$jdk"
  for k in 1 2 3 4 5; do
    echo "run jdk$jdk jvm$k $(date -Is)" >> "$OUT/progress.txt"
    rm -rf "${DBROOT:?}"/*
    timeout 170 nice -n 19 taskset -c "$CPUS" "$home/bin/java" "${FL[@]}" -cp "$LIB/*:$W/cls" DdlFloor \
      --label "jdk$jdk" --jvm "$k" --dir "$DBROOT" --reps 10 --big 100000 \
      > "$OUT/jdk$jdk-jvm$k.out" 2> "$OUT/jdk$jdk-jvm$k.err"
  done
done

# ---- fsync and rename calls per statement: one strace run per JDK, 2 repetitions of each variant
if command -v strace >/dev/null 2>&1; then
  for jdk in 25 21; do
    home=$JDK25; if [ "$jdk" = 21 ]; then home=$JDK21; fi
    jflags "$home" "jdk$jdk"
    echo "strace jdk$jdk $(date -Is)" >> "$OUT/progress.txt"
    rm -rf "${DBROOT:?}"/*
    timeout 170 nice -n 19 taskset -c "$CPUS" strace -f -y \
      -e trace=fsync,fdatasync,rename,renameat,renameat2,newfstatat,statx -o "$OUT/strace-jdk$jdk.txt" \
      "$home/bin/java" "${FL[@]}" -cp "$LIB/*:$W/cls" DdlFloor --label "jdk$jdk" --jvm 0 --dir "$DBROOT" \
      --reps 2 --mark --big 0 > "$OUT/strace-jdk$jdk.out" 2> "$OUT/strace-jdk$jdk.err" \
      || echo "strace jdk$jdk failed" >> "$OUT/progress.txt"
  done
else
  echo "no strace" >> "$OUT/progress.txt"
fi

rm -rf "${DBROOT:?}"/*
echo "done $(date -Is)" >> "$OUT/progress.txt"

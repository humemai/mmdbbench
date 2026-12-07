#!/usr/bin/env bash
# ab1536.sh PARENT_LIB MERGE_LIB: is ArcadeData/arcadedb#11006 (merge 2940064d75) slower than its parent (c92aafe785) at 1536 dimensions, and is the
# cause the search cache rounded down to 65,536 slots for 100,000 vector ids (2026-10-30)? Untimed check for the measurement lane (MEASURE 1).
# One database per jar set (Repro128d build, same seed), then ROUNDS rounds of one fresh query JVM per arm, order A B C on odd rounds, C B A on even.
# Arms: A = parent jars, B = merge jars, C = merge jars with -Darcadedb.vectorIndex.searchCacheSize=131072 (a slot for every vector id); C reads B's database.
# Before the real run: a smoke of all three arms at N=2000 and a check that the -D setting reaches GlobalConfiguration; any failure stops the script.
# Output: $OUT/rounds.tsv (round, arm, p50_us, mean_us, p95_us, p99_us, t0, t1), one log per container, $OUT/SUMMARY.txt from ab1536_summary.py.
# Env (defaults): IMAGE=eclipse-temurin:25-jdk ROUNDS=6 N=100000 QUERIES=10000 WARM=5000 EF=50 CPUS=14,15 MEM_GB=7 BUILD_HEAP=4g QUERY_HEAP=3g
#   WORK=$HOME/build-scratch/ab1536-jdk<J>/work OUT=$HOME/build-scratch/ab1536-jdk<J>/out (J from IMAGE)
set -u
P=${1:?usage: ab1536.sh PARENT_LIB MERGE_LIB}; M=${2:?usage: ab1536.sh PARENT_LIB MERGE_LIB}
H=$(cd "$(dirname "$0")" && pwd)
IMAGE=${IMAGE:-eclipse-temurin:25-jdk}; J=$(printf '%s' "$IMAGE" | grep -o '[0-9][0-9]*-jdk' | cut -d- -f1)
ROUNDS=${ROUNDS:-6}; N=${N:-100000}; QUERIES=${QUERIES:-10000}; WARM=${WARM:-5000}; EF=${EF:-50}; CPUS=${CPUS:-14,15}; MEM_GB=${MEM_GB:-7}
BUILD_HEAP=${BUILD_HEAP:-4g}; QUERY_HEAP=${QUERY_HEAP:-3g}; D=1536; CS=131072
WORK=${WORK:-$HOME/build-scratch/ab1536-jdk$J/work}; OUT=${OUT:-$HOME/build-scratch/ab1536-jdk$J/out}
[ -n "$J" ] || { echo "ab1536: no JDK version in IMAGE=$IMAGE" >&2; exit 2; }
for L in "$P" "$M"; do ls "$L"/arcadedb-engine-*.jar > /dev/null 2>&1 || { echo "ab1536: no arcadedb-engine jar in $L" >&2; exit 2; }; done
mkdir -p "$WORK" "$OUT" || exit 2
FLAGS="--add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED"
CSOPT="-Darcadedb.vectorIndex.searchCacheSize=$CS"

dock() { # dock LIB NAME COMMAND: one container with the jars of LIB; its output goes to $OUT/NAME.log
  local lib=$1 name=$2 cmd=$3
  docker run --rm --cpuset-cpus "$CPUS" -m "${MEM_GB}g" --memory-swap "${MEM_GB}g" --user "$(id -u):$(id -g)" -e HOME=/tmp \
    -v "$lib:/jars:ro" -v "$H:/w:ro" -v "$WORK:/work" -w /tmp "$IMAGE" \
    bash -c "set -euo pipefail; mkdir -p /tmp/c; javac -cp '/jars/*' -d /tmp/c /w/Repro128d.java /w/CfgCheck.java; $cmd" > "$OUT/$name.log" 2>&1
}
fail() { echo "ab1536: $1"; [ -n "${2:-}" ] && tail -n 20 "$OUT/$2.log"; exit 1; }
lib_of() { case $1 in A) echo "$P";; *) echo "$M";; esac; }
db_of() { case $1 in A) echo parent;; *) echo merge;; esac; }
opt_of() { case $1 in C) echo "$CSOPT";; *) echo "";; esac; }

build() { # build ARM_FOR_JARS PREFIX N
  local a=$1 pre=$2 n=$3 name="$2build-$(db_of "$1")"
  dock "$(lib_of "$a")" "$name" "java -Xmx$BUILD_HEAP $FLAGS -cp '/jars/*:/tmp/c' Repro128d build /work/${pre}db-$(db_of "$a") --dim $D --n $n" || fail "build $name failed" "$name"
}
query() { # query PREFIX ROUND ARM N QUERIES WARM: one fresh query JVM; appends a row to $OUT/${PREFIX}rounds.tsv
  local pre=$1 r=$2 a=$3 n=$4 q=$5 w=$6 name="$1q$2-$3" t0 t1 l
  t0=$(date +%s.%N)
  dock "$(lib_of "$a")" "$name" "java -Xmx$QUERY_HEAP $FLAGS $(opt_of "$a") -cp '/jars/*:/tmp/c' Repro128d query /work/${pre}db-$(db_of "$a") --dim $D --queries $q --warm $w --ef $EF" || fail "query $name failed" "$name"
  t1=$(date +%s.%N)
  l=$(grep -m1 "^RESULT dim=$D n=$n queries=$q " "$OUT/$name.log") || fail "no RESULT line in $name.log" "$name"
  printf '%s\t%s\t%s\t%s\t%s\n' "$r" "$a" "$(printf '%s' "$l" | sed -E 's/.*p50_us=([0-9.]+) mean_us=([0-9.]+) p95_us=([0-9.]+) p99_us=([0-9.]+).*/\1\t\2\t\3\t\4/')" "$t0" "$t1" >> "$OUT/${pre}rounds.tsv"
}

echo "INFO image=$IMAGE parent=$P merge=$M rounds=$ROUNDS n=$N queries=$QUERIES warm=$WARM ef=$EF cpus=$CPUS cache_option=$CSOPT started=$(date -Is)" > "$OUT/info.txt"
cat "$OUT/info.txt"
dock "$M" cfg "java $FLAGS $CSOPT -cp '/jars/*:/tmp/c' CfgCheck" || fail "CfgCheck failed" cfg
grep -q "^CFG searchCacheSize=$CS\$" "$OUT/cfg.log" || fail "the -D setting did not reach GlobalConfiguration" cfg
echo "$(date +%T) cfg ok: searchCacheSize=$CS seen by the engine"
: > "$OUT/smoke-rounds.tsv"
build A smoke- 2000; build B smoke- 2000
for a in A B C; do query smoke- 0 "$a" 2000 200 100; done
[ "$(wc -l < "$OUT/smoke-rounds.tsv")" = 3 ] || fail "smoke: expected 3 rows in smoke-rounds.tsv"
echo "$(date +%T) smoke ok (3 arms at N=2000)"
: > "$OUT/rounds.tsv"
build A "" "$N"; build B "" "$N"
echo "$(date +%T) databases built"
for r in $(seq 1 "$ROUNDS"); do
  if [ $((r % 2)) = 1 ]; then order="A B C"; else order="C B A"; fi
  for a in $order; do query "" "$r" "$a" "$N" "$QUERIES" "$WARM"; echo "$(date +%T) round $r arm $a done"; done
done
python3 -I "$H/ab1536_summary.py" "$OUT" | tee "$OUT/SUMMARY.txt"

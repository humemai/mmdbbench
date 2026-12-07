#!/usr/bin/env bash
# ab11103.sh PRE_LIB PARENT_LIB HEAD_LIB: parameterised copy of ab1536.sh (issue-128d-20261030) for the verification of ArcadeData/arcadedb#11103 (fix for #11071, 1536-d search
# slower since #11006 because the search cache capacity was rounded down below the id range). Same harness (Repro128d, copied byte for byte), same heap (query -Xmx3g, build -Xmx4g), same
# data (100,000 random unit vectors, seed 20261025, "quantization": "NONE", ef 50), same round design (one fresh query JVM per arm per round, order A B C on odd rounds, C B A on even).
# Arms: A = PRE_LIB (c92aafe785, the parent of the #11006 merge: what ab1536.sh called "parent"), B = PARENT_LIB (bc35db341d, the PR base: #11006 without the fix, what ab1536.sh called
# "merge" one fix earlier), C = HEAD_LIB (the PR head). No -D setting in any arm: the fix is the default, and the report's third arm (searchCacheSize=131072) is not rerun (its numbers
# are read from the old ab1536 outputs by make_comment.py). One database per jar set and dimension. Dimensions: 1536 (the regression) and 128 (the gain of #11006, which must be kept).
# Per dimension the query settings are those of the original: 1536 -> 10,000 timed queries after 5,000 warm-up (ab1536.sh), 128 -> 30,000 after 10,000 (run.sh of issue-128d-20261030).
# Before the real run: a smoke of all three arms at N=2000 in every dimension; any failure stops the script. Every query container prints the sha256 of the engine jar it ran with and it
# must match the jar folder of the arm. Untimed check for the measurement lane (MEASURE 1, cores 14,15), not the timed protocol.
# Output: $OUT/rounds.tsv (dim, round, arm, p50_us, mean_us, p95_us, p99_us, t0, t1), info.txt, one log per container, SUMMARY.txt from ab11103_summary.py.
# Env (defaults): IMAGE=eclipse-temurin:25-jdk ROUNDS=10 DIMS="1536 128" N=100000 EF=50 CPUS=14,15 MEM_GB=7 BUILD_HEAP=4g QUERY_HEAP=3g Q1536=10000 W1536=5000 Q128=30000 W128=10000
#   OUTROOT=$HOME/build-scratch/verify-11103-20261102 WORK=$OUTROOT/jdk<J>/work OUT=$OUTROOT/jdk<J>/out (J from IMAGE)  EXP_A EXP_B EXP_C = the full commits the jar folders must hold (run.sh sets them)
# ROUNDS=10: the claim at 128 dimensions is "no change" and the gain at 1536 is under 1.3x against the pre-#11006 jars, so 10 rounds on both JDKs (memory: repetitions scale with the claim).
set -u
PRE=${1:?usage: ab11103.sh PRE_LIB PARENT_LIB HEAD_LIB}; BASE=${2:?usage: ab11103.sh PRE_LIB PARENT_LIB HEAD_LIB}; HEADL=${3:?usage: ab11103.sh PRE_LIB PARENT_LIB HEAD_LIB}
H=$(cd "$(dirname "$0")" && pwd)
IMAGE=${IMAGE:-eclipse-temurin:25-jdk}; J=$(printf '%s' "$IMAGE" | grep -o '[0-9][0-9]*-jdk' | cut -d- -f1)
ROUNDS=${ROUNDS:-10}; DIMS=${DIMS:-"1536 128"}; N=${N:-100000}; EF=${EF:-50}; CPUS=${CPUS:-14,15}; MEM_GB=${MEM_GB:-7}
BUILD_HEAP=${BUILD_HEAP:-4g}; QUERY_HEAP=${QUERY_HEAP:-3g}
Q1536=${Q1536:-10000}; W1536=${W1536:-5000}; Q128=${Q128:-30000}; W128=${W128:-10000}
OUTROOT=${OUTROOT:-$HOME/build-scratch/verify-11103-20261102}
WORK=${WORK:-$OUTROOT/jdk$J/work}; OUT=${OUT:-$OUTROOT/jdk$J/out}
EXP_A=${EXP_A:-}; EXP_B=${EXP_B:-}; EXP_C=${EXP_C:-}
[ -n "$J" ] || { echo "ab11103: no JDK version in IMAGE=$IMAGE" >&2; exit 2; }
[ -n "$WORK" ] && [ -n "$OUT" ] || { echo "ab11103: empty WORK or OUT" >&2; exit 2; }
lib_of() { case $1 in A) echo "$PRE";; B) echo "$BASE";; *) echo "$HEADL";; esac; }
name_of() { case $1 in A) echo pre;; B) echo base;; *) echo head;; esac; }
exp_of() { case $1 in A) echo "$EXP_A";; B) echo "$EXP_B";; *) echo "$EXP_C";; esac; }
qw_of() { case $1 in 1536) echo "$Q1536 $W1536";; *) echo "$Q128 $W128";; esac; }
SHA_A=; SHA_B=; SHA_C=
for a in A B C; do
  L=$(lib_of $a)
  [ "$(ls "$L"/arcadedb-engine-*.jar 2> /dev/null | wc -l)" = 1 ] || { echo "ab11103: expected one arcadedb-engine jar in $L" >&2; exit 2; }
  commit=$(sed -n 's/^commit: //p' "$L/../BUILD-INFO.txt" 2> /dev/null)
  if [ -n "$(exp_of $a)" ]; then [ "$commit" = "$(exp_of $a)" ] || { echo "ab11103: arm $a: $L/../BUILD-INFO.txt commit '$commit' is not $(exp_of $a)" >&2; exit 2; }; fi
  eval "SHA_$a=\$(sha256sum \"\$L\"/arcadedb-engine-*.jar | cut -c1-16)"
done
sha_of() { case $1 in A) echo "$SHA_A";; B) echo "$SHA_B";; *) echo "$SHA_C";; esac; }
mkdir -p "$WORK" "$OUT" || exit 2
FLAGS="--add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED"

dock() { # dock LIB NAME COMMAND: one container with the jars of LIB; its output goes to $OUT/NAME.log
  local lib=$1 name=$2 cmd=$3
  docker run --rm --cpuset-cpus "$CPUS" -m "${MEM_GB}g" --memory-swap "${MEM_GB}g" --user "$(id -u):$(id -g)" -e HOME=/tmp \
    -v "$lib:/jars:ro" -v "$H:/w:ro" -v "$WORK:/work" -w /tmp "$IMAGE" \
    bash -c "set -euo pipefail; mkdir -p /tmp/c; javac -cp '/jars/*' -d /tmp/c /w/Repro128d.java; $cmd" > "$OUT/$name.log" 2>&1
}
fail() { echo "ab11103: $1"; [ -n "${2:-}" ] && tail -n 20 "$OUT/$2.log"; exit 1; }

build() { # build ARM PREFIX DIM N
  local a=$1 pre=$2 d=$3 n=$4 name="$2build-$1-d$3" db="$2db-$1-d$3"
  rm -rf "${WORK:?}/$db" && dock "$(lib_of "$a")" "$name" "java -Xmx$BUILD_HEAP $FLAGS -cp '/jars/*:/tmp/c' Repro128d build /work/$db --dim $d --n $n" || fail "build $name failed" "$name"
  grep -q "^INFO build engine=.*(build $(exp_of "$a")" "$OUT/$name.log" || [ -z "$(exp_of "$a")" ] || fail "$name.log: the engine build is not $(exp_of "$a")" "$name"
}
query() { # query PREFIX DIM ROUND ARM N QUERIES WARM: one fresh query JVM; appends a row to $OUT/${PREFIX}rounds.tsv
  local pre=$1 d=$2 r=$3 a=$4 n=$5 q=$6 w=$7 name="$1q$2-$3-$4" db="$1db-$4-d$2" t0 t1 l s
  t0=$(date +%s.%N)
  dock "$(lib_of "$a")" "$name" "sha256sum /jars/arcadedb-engine-*.jar | cut -c1-16 | sed 's/^/ENGINE_SHA256_16 /'; java -Xmx$QUERY_HEAP $FLAGS -cp '/jars/*:/tmp/c' Repro128d query /work/$db --dim $d --queries $q --warm $w --ef $EF" || fail "query $name failed" "$name"
  t1=$(date +%s.%N)
  s=$(sed -n 's/^ENGINE_SHA256_16 //p' "$OUT/$name.log" | head -n 1)
  [ "$s" = "$(sha_of "$a")" ] || fail "$name.log: engine jar sha256 '$s' is not the one of arm $a ($(sha_of "$a"))" "$name"
  l=$(grep -m1 "^RESULT dim=$d n=$n queries=$q " "$OUT/$name.log") || fail "no RESULT line in $name.log" "$name"
  printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$d" "$r" "$a" "$(printf '%s' "$l" | sed -E 's/.*p50_us=([0-9.]+) mean_us=([0-9.]+) p95_us=([0-9.]+) p99_us=([0-9.]+).*/\1\t\2\t\3\t\4/')" "$t0" "$t1" >> "$OUT/${pre}rounds.tsv"
}

{
  echo "INFO image=$IMAGE rounds=$ROUNDS dims=$DIMS n=$N ef=$EF cpus=$CPUS mem_gb=$MEM_GB build_heap=$BUILD_HEAP query_heap=$QUERY_HEAP q1536=$Q1536/$W1536 q128=$Q128/$W128 started=$(date -Is)"
  for a in A B C; do echo "JAR $a $(name_of $a) lib=$(lib_of $a) commit=$(sed -n 's/^commit: //p' "$(lib_of $a)/../BUILD-INFO.txt") engine_sha256_16=$(sha_of $a)"; done
} > "$OUT/info.txt"
cat "$OUT/info.txt"
: > "$OUT/smoke-rounds.tsv"
for d in $DIMS; do
  build A smoke- "$d" 2000; build B smoke- "$d" 2000; build C smoke- "$d" 2000
  for a in A B C; do query smoke- "$d" 0 "$a" 2000 200 100; done
done
[ "$(wc -l < "$OUT/smoke-rounds.tsv")" = $(( 3 * $(echo $DIMS | wc -w) )) ] || fail "smoke: expected 3 rows per dimension in smoke-rounds.tsv"
echo "$(date +%T) smoke ok (3 arms at N=2000, dims $DIMS)"
: > "$OUT/rounds.tsv"
for d in $DIMS; do
  build A "" "$d" "$N"; build B "" "$d" "$N"; build C "" "$d" "$N"
  echo "$(date +%T) databases built, dim $d"
  read -r q w <<< "$(qw_of "$d")"
  for r in $(seq 1 "$ROUNDS"); do
    if [ $((r % 2)) = 1 ]; then order="A B C"; else order="C B A"; fi
    for a in $order; do query "" "$d" "$r" "$a" "$N" "$q" "$w"; echo "$(date +%T) dim $d round $r arm $a done"; done
  done
done
uv run --no-project python -I "$H/ab11103_summary.py" "$OUT" > "$OUT/SUMMARY.txt"; rc=$?
cat "$OUT/SUMMARY.txt"
exit $rc

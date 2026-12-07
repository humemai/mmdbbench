#!/usr/bin/env bash
# Mini, detached. Waits for the builds and the golden database, then queries a fresh copy of the same database with three engines
# (before = parent of the #11319 merge, merge = efe93a598d, cur = build 7c6271896839) on JDK 25 (cores 12-13) and JDK 21 (cores 14-15),
# at the same time, six rounds each, the order of the three engines rotating so that every engine is first, second and third twice.
# Every run: copy of the golden database, one container, Verify11298.java, nice 19, -Xmx5g.
set -uo pipefail
D="$HOME/build-scratch/arcadedb-13096"; V="$D/v3"; S=/tmp/v3s
rm -f "$V/logs/Q_DONE"
for i in $(seq 1 360); do [ -f "$V/logs/BUILD_DONE" ] && [ -f "$V/logs/GOLDEN_DONE" ] && break; [ -f "$V/logs/BUILD_FAILED" ] && { echo "build failed"; exit 3; }; sleep 10; done
[ -f "$V/logs/BUILD_DONE" ] && [ -f "$V/logs/GOLDEN_DONE" ] || { echo "waited 60 min, not ready"; exit 3; }
mkdir -p "$V/q-out" "$V/work"

jars_of() { # engine jdk
  case "$1" in
    before) echo "$V/jars/11298-before-jdk$2" ;;
    merge) echo "$V/jars/11298-merge-jdk$2" ;;
    cur) echo "$D/jars/jdk$2" ;;
  esac
}

lane() { # jdk image cpus
  local jdk=$1 image=$2 cpus=$3 round=0
  local orders=("before merge cur" "cur merge before" "merge cur before" "before cur merge" "cur before merge" "merge before cur")
  for order in "${orders[@]}"; do
    round=$((round + 1))
    for eng in $order; do
      local run="jdk$jdk-$eng-r$round" jars; jars=$(jars_of "$eng" "$jdk")
      local w="$V/work/$run"
      case "$w" in "$V"/work/*) rm -rf "$w" ;; *) echo BAD-PATH; return 2 ;; esac
      mkdir -p "$w" && cp -a "$V/golden/binary-rerank-cost" "$w/" || { echo "copy failed $run"; return 2; }
      local dump=""; [ "$round" = 1 ] && dump="dump=/work/answers-jdk$jdk-$eng.txt"
      docker run --rm --name "v3-q-$run" --cpuset-cpus="$cpus" --memory=10g -u "$(id -u):$(id -g)" -e HOME=/hm \
        -v "$jars:/jars:ro" -v "$S:/v:ro" -v "$w:/work" -v "$D/home:/hm:ro" -w /work \
        --entrypoint bash "$image" -c "java -version 2>&1 | head -2; nice -n 19 java -Xmx5g --add-modules jdk.incubator.vector --enable-native-access=ALL-UNNAMED --class-path '/jars/*' /v/Verify11298.java dir=/work label=$eng-r$round $dump 2>&1 | grep -v -E ' INFO +\[|WARNING: Using incubator'" \
        > "$V/q-out/$run.txt" 2>&1
      echo "$run rc=$?"
      [ -n "$dump" ] && cp "$w/answers-jdk$jdk-$eng.txt" "$V/q-out/" 2>/dev/null
      rm -rf "$w"
    done
  done
}
lane 25 eclipse-temurin:25-jdk 12,13 > "$V/logs/lane25.log" 2>&1 &
p1=$!
lane 21 maven:3.9-eclipse-temurin-21 14,15 > "$V/logs/lane21.log" 2>&1 &
p2=$!
wait $p1; r1=$?; wait $p2; r2=$?
echo "lanes done rc25=$r1 rc21=$r2 $(date -u +%FT%TZ)"
touch "$V/logs/Q_DONE"

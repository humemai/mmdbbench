#!/bin/bash
# verify_8339.sh: the #8335 and #8333 repros as filed, before (3440a871a9, what they were filed against) and after
# (ab91649b43, the merge of PR #8339), each on its own image's jars, Temurin 25 + compact object headers and Temurin
# 21, cores 0-3, 4g heap, fresh databases per (engine, JDK). #8333 at 4M rows under maxPageRAM=256 as filed.
V=$BUILD_SCRATCH/verify-8339
COMMON=(-Xms4g -Xmx4g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED --add-opens=java.base/java.lang=ALL-UNNAMED --add-opens=java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED)
jdks=("eclipse-temurin:25-jdk -XX:+UseCompactObjectHeaders" "eclipse-temurin:21-jdk")
for eng in 3440a871a9 ab91649b43; do
  for arm in "${jdks[@]}"; do
    read -r image flag <<<"$arm"
    J=(docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 0-3 -m 8g -e HOME=/w -v $V:/w -w /w "$image" java "${COMMON[@]}" ${flag:-})
    echo "=== #8335 engine $eng on $image ${flag:-}"
    rm -rf $V/db-gav
    "${J[@]}" -cp "/w/lib-$eng/*:/w/cls-$eng" GavPerEdgeAggregation /w/db-gav 65000 5 2>&1 \
      | grep -oE 'RESULT.*|[0-9.]+-SNAPSHOT \(build [0-9a-f]{10}.*|^[+].*|^  [+].*|Execution Time.*|[A-Za-z]+(Exception|Error):.*'
    rm -rf $V/db-gav
    echo "=== #8333 engine $eng on $image ${flag:-}"
    rm -rf $V/db-ship
    "${J[@]}" -Darcadedb.maxPageRAM=256 -cp "/w/lib-$eng/*:/w/cls-$eng" ShipdateIndexScale /w/db-ship 4000000 3 2>&1 \
      | grep -oE 'RESULT.*|answers identical.*|Q1 with.*|Q1 without.*|[0-9.]+-SNAPSHOT.*rows loaded.*|[A-Za-z]+(Exception|Error):.*'
    rm -rf $V/db-ship
  done
done
echo "VERIFY DONE"

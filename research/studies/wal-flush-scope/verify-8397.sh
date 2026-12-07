#!/bin/bash
# verify.sh: WalFlushScope (#8352) before (5f8b817097, filed against) and after (7effa0950e, carries PR #8397),
# each on its own image's jars, Temurin 25 + compact object headers and Temurin 21, cores 0-3
V=$BUILD_SCRATCH/verify-8397
COMMON=(--add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED --add-opens=java.base/java.lang=ALL-UNNAMED --add-opens=java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED)
jdks=("eclipse-temurin:25-jdk -XX:+UseCompactObjectHeaders" "eclipse-temurin:21-jdk")
for eng in 5f8b817097 7effa0950e; do
  for arm in "${jdks[@]}"; do
    read -r image flag <<<"$arm"; echo "=== engine $eng on $image ${flag:-}"
    rm -rf $V/db
    docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 0-3 -e HOME=/w -v $V:/w -w /w "$image" java "${COMMON[@]}" ${flag:-} \
      -cp "/w/lib-$eng/*:/w/cls-$eng" WalFlushScope /w/db 2>&1 | grep -oE 'RESULT.*|[0-9.]+-SNAPSHOT \(build [0-9a-f]{10}.*|[A-Za-z]+(Exception|Error):.*'
  done
done

#!/bin/bash
# run.sh: WalFlushScope on Temurin 25 + compact object headers, then Temurin 21, cores 0-3; engine = the published
# 26.10.1-SNAPSHOT image's jars (lib/)
COMMON=(--add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED --add-opens=java.base/java.lang=ALL-UNNAMED --add-opens=java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED)
arms=("eclipse-temurin:25-jdk -XX:+UseCompactObjectHeaders" "eclipse-temurin:21-jdk")
for arm in "${arms[@]}"; do
  read -r image flag <<<"$arm"; echo "== $image ${flag:-}"
  docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 0-3 -e HOME=/w -v "$PWD":/w -w /w "$image" \
    java "${COMMON[@]}" ${flag:-} -cp '/w/lib/*:/w/cls' WalFlushScope /w/db 2>&1 \
    | grep -oE 'RESULT.*|[0-9.]+-SNAPSHOT \(build [0-9a-f]{10}.*|[A-Za-z]+(Exception|Error).*'
done

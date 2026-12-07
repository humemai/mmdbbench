#!/bin/bash
# run.sh <persons> <reps>: Temurin 25 + compact object headers, then Temurin 21, cores 0-3, 4g heap
persons=$1; reps=$2
COMMON="-Xms4g -Xmx4g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED --add-opens=java.base/java.lang=ALL-UNNAMED --add-opens=java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED"
arms=("eclipse-temurin:25-jdk -XX:+UseCompactObjectHeaders" "eclipse-temurin:21-jdk")
for arm in "${arms[@]}"; do
  read -r image flag <<<"$arm"; echo "== $image ${flag:-} persons=$persons reps=$reps"
  docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 0-3 -m 8g -e HOME=/w -v "$PWD":/w -w /w "$image" \
    java $COMMON ${flag:-} -cp '/w/lib/*:/w/cls' GavPerEdgeAggregation /w/db "$persons" "$reps" 2>&1 \
    | grep -vE 'WARNING|^\s*$' | grep -oE 'RESULT.*|view READY.*|[0-9.]+-SNAPSHOT.*loaded.*|PROFILE.*|^[+ ].*|Execution Time.*|[A-Za-z]+(Exception|Error).*'
done

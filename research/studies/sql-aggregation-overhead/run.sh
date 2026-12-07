#!/bin/bash
# run.sh <rows> <reps> [profile-query]: Temurin 25 + compact object headers, cores 0-3, 4g heap, the published
# 26.10.1-SNAPSHOT image's jars (lib/, ab91649b43, which carries #8311, #8312, #8339)
COMMON=(-Xms4g -Xmx4g --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED --add-opens=java.base/java.lang=ALL-UNNAMED --add-opens=java.base/java.nio.channels.spi=ALL-UNNAMED --add-opens=java.base/java.util.concurrent.atomic=ALL-UNNAMED -XX:+UseCompactObjectHeaders)
docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 0-3 -m 8g -e HOME=/w -v "$PWD":/w -w /w eclipse-temurin:25-jdk \
  java "${COMMON[@]}" ${3:+-Dprofile=$3} -cp "/w/${LIB:-lib}/*:/w/cls" TpchAggProfile /w/db "$1" "$2" 2>&1 \
  | grep -vE 'WARNING|incubator|^\s*$' | grep -E 'RESULT|SNAPSHOT|^    |JFR|SQL :|loop:|Exception|Error'

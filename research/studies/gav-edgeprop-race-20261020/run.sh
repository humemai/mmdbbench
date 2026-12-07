#!/usr/bin/env bash
# REMOVE WHEN: see EdgePropRace.java. run.sh <sha10> <ep|none> <commits> [cpus] [set+delete|delete|set]: one run, output out/<sha>-<ep|none>.txt (appended).
H=$(cd "$(dirname "$0")" && pwd); S=$1; mkdir -p "$H/out"; D=$(mktemp -d ~/build-scratch/eprace-XXXX)
docker run --rm --cpuset-cpus ${4:-8-9} -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$S/arcadedb-lib:/alib:ro -v "$H:/src:ro" \
  eclipse-temurin:25-jdk java -Xmx2g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector -cp '/alib/*' /src/EdgePropRace.java /d/db $2 $3 ${5:-set+delete} 2>&1 | grep -a -E "^engine|RESULT|Exception" | sed 's/.*RESULT/RESULT/' >> "$H/out/$S-$2.txt"
rm -rf "${D:?}"

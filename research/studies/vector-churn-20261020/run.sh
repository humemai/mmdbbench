#!/usr/bin/env bash
# REMOVE WHEN: see VecChurn.java. run.sh <sha10> <n> <dim> <rounds> <frac> [cpus]: one run, JDK 25, out/<sha>-<n>-<dim>-<rounds>-<frac>.txt
H=$(cd "$(dirname "$0")" && pwd); S=$1; C=${6:-6-7}; mkdir -p "$H/out"; D=$(mktemp -d ~/build-scratch/vchurn-XXXX)
docker run --rm --cpuset-cpus "$C" -m 4g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$S/arcadedb-lib:/alib:ro -v "$H:/src:ro" \
  eclipse-temurin:25-jdk java -Xmx3g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector -cp '/alib/*' /src/VecChurn.java /d/db $2 $3 $4 $5 2>&1 | grep -a -E "RESULT|Exception|error:" > "$H/out/$S-$2-$3-$4-$5.txt"
rm -rf "${D:?}"

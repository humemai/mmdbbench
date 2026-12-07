#!/usr/bin/env bash
# REMOVE WHEN: see VecRecall.java. runv.sh <sha10> <n> <dim> <method> <maxconn> <beam> <buckets> <tx> [cpus]: one VecRecall run -> out/vr-<sha>-<args>.txt, vectors/queries/truth in ~/build-scratch/vrecall-data
H=$(cd "$(dirname "$0")" && pwd); S=$1; C=${9:-2-5}; mkdir -p "$H/out" ~/build-scratch/vrecall-data; D=$(mktemp -d ~/build-scratch/vrecall-XXXX)
nice -n 10 docker run --rm --cpuset-cpus "$C" -m 5g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/vrecall-data:/data -v ~/build-scratch/jars-$S/arcadedb-lib:/alib:ro -v "$H:/src:ro" \
  eclipse-temurin:25-jdk java -Xmx3g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector -cp '/alib/*' /src/VecRecall.java /d/db $2 $3 $4 $5 $6 $7 $8 /data 2>&1 | grep -a -E "RESULT|Exception|error:" > "$H/out/vr-$S-$2-$3-$4-$5-$6-$7-$8.txt"
rm -rf "${D:?}"

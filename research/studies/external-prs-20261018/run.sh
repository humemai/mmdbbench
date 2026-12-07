#!/bin/bash
# usage: run.sh X.java sha10 jdk(21|25)
cd $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/external-prs-20261018
LIB=$HOME/build-scratch/jars-$2/arcadedb-lib
D=$(mktemp -d ~/build-scratch/pvx-XXXX)
if [ "$3" = 25 ]; then IMG=eclipse-temurin:25-jdk; FL="-XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector"; else IMG=eclipse-temurin:21-jdk; FL="--add-modules=jdk.incubator.vector"; fi
docker run --rm --cpuset-cpus 0-3 -m 4g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v "$LIB:/alib:ro" -v "$PWD:/src:ro" $IMG java -Xmx2g $FL -cp '/alib/*' /src/$1 /d 2>&1 | grep -E 'RESULT|\[|Exception|Error' | grep -v WARN
rm -rf $D

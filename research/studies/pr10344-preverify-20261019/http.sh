#!/bin/bash
# REMOVE WHEN: PR ArcadeData/arcadedb#10344 is merged or closed and its pre-verify comment is posted.
# http.sh <jarsSHA10> <label>; cores 12-13; appends to out/http.txt
W=$(cd "$(dirname "$0")" && pwd); SHA=$1; L=$2; S=$HOME/build-scratch/http-0419-$L; rm -rf $S; mkdir -p $S; chmod 777 $S
docker run --rm --cpuset-cpus 12-13 -m 3g --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp -v $HOME/build-scratch/jars-$SHA/arcadedb-lib:/alib:ro -v $W:/src:ro -v $S:/db eclipse-temurin:25-jdk java -Xmx2g -XX:+UseCompactObjectHeaders -cp '/alib/*' /src/HttpSorted.java /db/d 2>&1 | grep -oE 'HTTPRESULT.*|Exception[^\n]*' | sed "s/^/$L /" >> $W/out/http.txt
rm -rf $S

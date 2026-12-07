#!/bin/bash
# REMOVE WHEN: PR ArcadeData/arcadedb#10344 is merged or closed and its pre-verify comment is posted.
# dup.sh <jarsSHA10> <jdk> ; DupCheck 1M DEFAULT, no duplicate and one duplicate, cores 12-13; appends to out/dupcheck.txt
W=$(cd "$(dirname "$0")" && pwd); SHA=$1; J=$2; FLAG=""; [ "$J" = 25 ] && FLAG=-XX:+UseCompactObjectHeaders
for dup in 0 1; do
S=$HOME/build-scratch/dup-0419-$SHA-$J-$dup; rm -rf $S; mkdir -p $S; chmod 777 $S
docker run --rm --cpuset-cpus 12-13 -m 4g --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp -v $HOME/build-scratch/jars-$SHA/arcadedb-lib:/alib:ro -v $W:/src:ro -v $S:/db eclipse-temurin:$J-jdk java -Xmx3g $FLAG --add-modules=jdk.incubator.vector -cp '/alib/*' /src/DupCheck.java /db/d 1000000 DEFAULT $dup 2>&1 | grep -oE 'RESULT.*|[A-Za-z.]*(Exception|Error)[^\n]*' | sed "s/^/$SHA jdk$J /" >> $W/out/dupcheck.txt
rm -rf $S
done

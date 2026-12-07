#!/bin/bash
# REMOVE WHEN: the unique-string-key CREATE INDEX slowdown (2026-10-19) is filed or dropped.
# run.sh <jarsSHA> <N> <kind> <mode> <payload> [extra java opts]; output: out/<tag>.txt (timestamped progress)
SHA=$1; N=$2; K=$3; M=$4; P=$5; X=$6; W=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/index-build-unique-20261019
TAG=$SHA-$N-$K-$M-$P; S=$HOME/build-scratch/ibu-0419-$TAG; mkdir -p $S $W/out; chmod 777 $S
docker run --rm --cpuset-cpus 8-11 -m 8g --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp -v $HOME/build-scratch/jars-$SHA/arcadedb-lib:/alib:ro -v $W:/src:ro -v $S:/db eclipse-temurin:25-jdk java -Xmx5g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector $X -cp '/alib/*' /src/UniqueIndexBuild.java /db/d $N $K $M $P 2>&1 | python3 $W/ts.py > $W/out/$TAG.txt
rm -rf $S
python3 $W/rates.py $W/out/$TAG.txt $N | sed "s/^/$TAG /" >> $W/out/summary.txt

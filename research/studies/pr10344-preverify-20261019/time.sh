#!/bin/bash
# REMOVE WHEN: PR ArcadeData/arcadedb#10344 is merged or closed and its pre-verify comment is posted.
# time.sh <jarsSHA10> <N> <label> [extra java opts]: UNIQUE DEFAULT build, JDK 25, cores 4-5; appends "label N BUILD_MS x entries y" to out/timing.txt
W=$(cd "$(dirname "$0")" && pwd); SHA=$1; N=$2; L=$3; X=$4
S=$HOME/build-scratch/tim-0419-$L-$N; rm -rf $S; mkdir -p $S; chmod 777 $S
R=$(docker run --rm --cpuset-cpus 4-5 -m 4g --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp -v $HOME/build-scratch/jars-$SHA/arcadedb-lib:/alib:ro -v $W:/src:ro -v $S:/db eclipse-temurin:25-jdk java -Xmx3g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector $X -cp '/alib/*' /src/UniqueIndexBuild.java /db/d $N UNIQUE DEFAULT 200 2>&1 | grep -oE 'BUILD_MS.*|LOAD [0-9]+ in [0-9.]+ s|[A-Za-z.]*(Exception|Error)[^\n]*' | tr '\n' ' ')
echo "$L $N $R" >> $W/out/timing.txt
rm -rf $S

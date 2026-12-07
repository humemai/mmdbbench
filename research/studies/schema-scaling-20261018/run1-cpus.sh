#!/bin/bash
# usage: run1.sh tag jarsdir jdk(25|21) kind total [jfr]
F=~/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/schema-scaling-20261018
tag=$1; jars=$2; jdk=$3; kind=$4; total=$5; jfr=$6
av=$(awk '/MemAvailable/{print $2}' /proc/meminfo); [ "$av" -lt 12582912 ] && { echo "low mem $av" > $F/out/$tag.err; exit 1; }
D=~/build-scratch/sch-$tag; rm -rf $D; mkdir -p $D
flags="-Xmx2g -Dpolyglot.engine.WarnInterpreterOnly=false"
[ "$jdk" = 25 ] && flags="$flags -XX:+UseCompactObjectHeaders"
[ -n "$jfr" ] && flags="$flags -XX:StartFlightRecording=filename=/out/$tag.jfr,settings=profile"
docker run --rm --name sch-$tag --user "$(id -u):$(id -g)" --cpuset-cpus ${CPUSET:-12-13} -m 3g -e HOME=/tmp -w /tmp -v $jars:/alib:ro -v $F:/work:ro -v $F/out:/out -v $D:/data eclipse-temurin:$jdk-jdk java $flags -cp "/alib/*" /work/SchemaScale.java /data $kind $total 1000 > $F/out/$tag.csv 2> $F/out/$tag.log
rm -rf $D

#!/bin/bash
# REMOVE WHEN: the unique-string-key CREATE INDEX slowdown (2026-10-19) is filed or dropped.
# jfr.sh: 4M UNIQUE DEFAULT 200B on main with JFR over the late part of the build; prints top frames to out/jfr_top.txt
W=$HOME/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/index-build-unique-20261019; S=$HOME/build-scratch/ibu-0419-jfr; mkdir -p $S; chmod 777 $S
docker run --rm --cpuset-cpus 8-11 -m 8g --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp -v $HOME/build-scratch/jars-14ce29fb67/arcadedb-lib:/alib:ro -v $W:/src:ro -v $S:/db eclipse-temurin:25-jdk java -Xmx5g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector -XX:StartFlightRecording=delay=420s,duration=60s,filename=/db/ib.jfr,settings=profile -cp '/alib/*' /src/UniqueIndexBuild.java /db/d 4000000 UNIQUE DEFAULT 200 > $W/out/jfr_run.txt 2>&1
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -v $S:/db eclipse-temurin:25-jdk jfr print --events jdk.ExecutionSample /db/ib.jfr > $S/ev.txt
python3 $W/jfr_top.py $S/ev.txt > $W/out/jfr_top.txt
rm -rf $S
for c in "26.10.2 e5040d0339 2000000 UNIQUE DEFAULT 200" "main 14ce29fb67 2000000 UNIQUE DEFAULT 4096" "main 14ce29fb67 2000000 UNIQUE SORTED 4096" "main 14ce29fb67 2000000 NOTUNIQUE DEFAULT 4096"; do set -- $c; shift; $W/run.sh "$@"; done

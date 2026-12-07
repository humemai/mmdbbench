#!/usr/bin/env bash
# REMOVE WHEN: our #10264 is verified on PR #10347's merge commit e99aadbaef (done: see out-e99aadbaef-*.txt) and commented.
# MvSubquery on the merge jars, JDK 25 and 21, cores 8-9 (correctness only, one thread; the laptop sweep times on 6-7).
cd "$(dirname "$0")"; for S in e99aadbaef; do for J in 25 21; do X=""; [ $J = 25 ] && X="-XX:+UseCompactObjectHeaders"; D=$HOME/build-scratch/mvsq-$S-$J; rm -rf "${D:?}"; mkdir -p $D
  timeout 900 docker run --rm --cpuset-cpus 8-9 -m 3g --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp -v $HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro -v $PWD:/src:ro -v $D:/db eclipse-temurin:$J-jdk \
    java -Xmx2g $X -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/MvSubquery.java /db/d 2>&1 | grep -ao "RESULT .*" > out-$S-$J.txt; rm -rf "${D:?}"; echo "$S jdk$J $(grep -c RESULT out-$S-$J.txt) lines"; done; done
echo PV10347-DONE

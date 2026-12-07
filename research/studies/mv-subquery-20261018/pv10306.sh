#!/usr/bin/env bash
# REMOVE WHEN: PR #10306 (fixes our #10264) is pre-verified and, after its merge, verified. MvSubquery on the PR head and on main, JDK 25 and 21, cores 8-11.
cd "$(dirname "$0")"; H=0e344053a2; RUN=39144295735; L=$HOME/build-scratch/jars-$H/arcadedb-lib
until [ "$(gh run view $RUN -R humemai/arcadedb-embedded-python --json status --jq .status)" = completed ]; do sleep 60; done
[ -f $L/BUILD-INFO.txt ] || gh run download $RUN -R humemai/arcadedb-embedded-python -n arcadedb-lib -D $L; grep commit $L/BUILD-INFO.txt
for S in $H a830b2114a; do for J in 25 21; do X=""; [ $J = 25 ] && X="-XX:+UseCompactObjectHeaders"; D=$HOME/build-scratch/mvsq-$S-$J; rm -rf "${D:?}"; mkdir -p $D
  timeout 900 docker run --rm --cpuset-cpus 8-11 -m 3g --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp -v $HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro -v $PWD:/src:ro -v $D:/db eclipse-temurin:$J-jdk \
    java -Xmx2g $X -Dpolyglot.engine.WarnInterpreterOnly=false -cp '/alib/*' /src/MvSubquery.java /db/d 2>&1 | grep -ao "RESULT .*" > out-$S-$J.txt; rm -rf "${D:?}"; echo "$S jdk$J $(grep -c RESULT out-$S-$J.txt) lines"; done; done
echo PV10306-DONE

#!/bin/bash
# REMOVE WHEN: PR #10259 lazy-polyglot probe (issue #10245) is closed or its findings are filed upstream.
# usage: run2.sh <N|O> <c_case> [reps]  -- setup JVM (create+define), then fresh JVM runs the case on the persisted db
W=~/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/fresh-code-20261019-poly
case $1 in N) S=1e4c388285;; O) S=a830b2114a;; esac
SC=$(mktemp -d ~/build-scratch/poly-0419-XXXXXX)
dj(){ docker run --rm --cpuset-cpus 0-1 -m 2g --user "$(id -u):$(id -g)" -e HOME=/tmp -w /tmp -v $HOME/build-scratch/jars-$S/arcadedb-lib:/alib:ro -v $W:/src:ro -v $SC:/db eclipse-temurin:25-jdk java -Xmx1g -XX:+UseCompactObjectHeaders -cp '/alib/*' /src/Poly.java /db/d $1 2>&1 | grep -ao "RESULT .*\|error:.*"; }
dj setup >/dev/null
for i in $(seq 1 ${3:-1}); do dj $2 | head -3; done
rm -rf $SC

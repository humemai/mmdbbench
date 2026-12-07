#!/usr/bin/env bash
# verify-merge.sh SHA...: MeterFirstAsk on ~/build-scratch/jars-SHA (filed build 802233cb57 and a merge), JDK 21 (the image's) and 25
D=~/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/metricmeter-first-ask
for s in "$@"; do for jdk in 21 25; do
  T=$(mktemp -d ~/build-scratch/run-mfa-XXXXXX); mkdir -p $T/cls; cp $D/MeterFirstAsk.java $T/
  RUN="docker run --rm --user $(id -u):$(id -g) --cpuset-cpus 0-3 -e HOME=/w -v $T:/w -v $HOME/build-scratch/jars-$s:/alib:ro -w /w eclipse-temurin:$jdk-jdk"
  $RUN javac -nowarn -cp '/alib/*' -d /w/cls MeterFirstAsk.java 2>&1 | grep -v '^Note' || true
  EXTRA=""; [ "$jdk" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
  echo "## $s jdk$jdk"; $RUN java $EXTRA -cp '/alib/*:/w/cls' MeterFirstAsk 2>&1 | grep RESULT
  rm -rf $T
done; done

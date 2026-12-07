#!/usr/bin/env bash
# Copy of run.sh for main ea180479d7 (jars-ea180479d7). shapely is not in the offline uv cache, so the generator step is replaced by the baseline inputs out/main25/in (same seeded points/shapes).
# Outputs out/ea180479d7-<jdk>/{geo.txt,min.txt}. The shapely oracle step (compare.py) is NOT rerun: compare geo.txt/min.txt with the baseline instead.
J=$HOME/build-scratch/jars-ea180479d7/arcadedb-lib; H=$(cd "$(dirname "$0")" && pwd)
for JDK in 25 21; do TAG=ea180479d7-$JDK
  T=$(mktemp -d ~/build-scratch/geo-XXXXXX); mkdir -p $T/cls $T/in $T/db
  cp -r $H/out/main25/in/. $T/in/ || exit 1
  cp $H/Geo.java $H/Min.java $T/
  EX=""; [ "$JDK" = 25 ] && EX="-XX:+UseCompactObjectHeaders"
  D="docker run --rm --name geo-$TAG --user $(id -u):$(id -g) --cpuset-cpus 12-15 -m 4g -e HOME=/w -v $J:/alib:ro -v $T:/w -w /w eclipse-temurin:$JDK-jdk"
  $D javac -nowarn -cp '/alib/*' -d /w/cls Geo.java Min.java 2>&1 | grep -v '^Note'
  $D java -Xmx2g $EX --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/w/cls' ${MAIN:-Geo} /w/db /w/in /w/out.txt 2>&1 | grep -E 'MIN ' > $T/min.txt
  mkdir -p $H/out/$TAG; cp $T/out.txt $H/out/$TAG/geo.txt 2>/dev/null; cp $T/min.txt $H/out/$TAG/min.txt
  rm -rf "${T:?}"; echo "geo $JDK done $(date +%T)"
done

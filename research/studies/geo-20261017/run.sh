#!/usr/bin/env bash
# run.sh <jars-dir> <jdk> <tag>: gen inputs, compile+run Geo in a docker container named geo-<tag> on cores 12-15.
J=${1:?}; JDK=${2:-25}; TAG=${3:-main25}; H=$(cd "$(dirname "$0")" && pwd)
T=$(mktemp -d ~/build-scratch/geo-XXXXXX); mkdir -p $T/cls $T/in $T/db
(cd $H && uv run --no-project --with shapely python -I gen.py $T/in) || exit 1
cp $H/Geo.java $H/Min.java $T/
EX=""; [ "$JDK" = 25 ] && EX="-XX:+UseCompactObjectHeaders"
D="docker run --rm --name geo-$TAG --user $(id -u):$(id -g) --cpuset-cpus 12-15 -m 4g -e HOME=/w -v $J:/alib:ro -v $T:/w -w /w eclipse-temurin:$JDK-jdk"
$D javac -nowarn -cp '/alib/*' -d /w/cls Geo.java Min.java 2>&1 | grep -v '^Note'
$D java -Xmx2g $EX --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/alib/*:/w/cls' ${MAIN:-Geo} /w/db /w/in /w/out.txt 2>&1 | grep -E 'MIN ' > $T/min.txt
mkdir -p $H/out/$TAG; cp $T/out.txt $H/out/$TAG/geo.txt 2>/dev/null; cp $T/min.txt $H/out/$TAG/min.txt; cp -r $T/in $H/out/$TAG/in
rm -rf $T

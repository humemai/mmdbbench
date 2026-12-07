# REMOVE WHEN: the Graph Analytical View algo.* differential fuzz candidates (2026-10-19) are filed and verified on their fixes.

# run1.sh <Java file without .java> <sha10> <jdk> <args...>   e.g. run1.sh GavLightLoop 6d7e4400a3 25 SYNCHRONOUS
HERE=$(cd "$(dirname "$0")" && pwd); C=$1; B=$2; J=$3; shift 3; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
mkdir -p ~/build-scratch/gav-algo-fuzz "$HERE/out"; D=$(mktemp -d ~/build-scratch/gav-algo-fuzz/run-XXXX); F="$HERE/out/$C-$B-$J-$(echo "$@" | tr " " "-").txt"
docker run --rm --name gfuzz1-$B-$J-$$ --cpuset-cpus 8-9 -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$B/arcadedb-lib:/alib:ro -v "$HERE:/src:ro" \
  eclipse-temurin:$J-jdk java -Xmx2g $X --add-modules=jdk.incubator.vector -cp '/alib/*' /src/$C.java /d/db "$@" 2>&1 | grep -a --line-buffered -o "RESULT.*" > "$F"
rm -rf "$D"; grep -q "RESULT DONE" "$F" || { echo "INCOMPLETE OUTPUT ($(wc -l < "$F") lines), see $F"; exit 1; }; grep -c WRONG "$F"; cat "$F"

# REMOVE WHEN: the Graph Analytical View null node in algo results after an edge created and its vertex deleted in one transaction (algo fuzz, 2026-10-19) is filed and verified on its fix.
# run3.sh <sha10> <jdk> <mode SYNCHRONOUS|ASYNCHRONOUS|none>
HERE=$(cd "$(dirname "$0")" && pwd); B=$1; J=$2; shift 2; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
mkdir -p ~/build-scratch/gav-algo-fuzz "$HERE/out"; D=$(mktemp -d ~/build-scratch/gav-algo-fuzz/run-XXXX); F="$HERE/out/GavNullNode-$B-$J-$(echo "$@" | tr " " "-").txt"
docker run --rm --name gfuzz3-$B-$J-$$ --cpuset-cpus 8-9 -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$B/arcadedb-lib:/alib:ro -v "$HERE:/src:ro" \
  eclipse-temurin:$J-jdk java -Xmx2g $X --add-modules=jdk.incubator.vector -cp '/alib/*' /src/GavNullNode.java /d/db "$@" 2>&1 | grep -a --line-buffered -o "RESULT.*" > "$F"
rm -rf "$D"; grep -q "RESULT DONE" "$F" || { echo "INCOMPLETE OUTPUT ($(wc -l < "$F") lines), see $F"; exit 1; }; cat "$F"

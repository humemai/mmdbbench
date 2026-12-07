# REMOVE WHEN: the Graph Analytical View transient null node in algo.* right after commits that follow an edge-property update (background compaction) is filed and verified on its fix.
# runQ.sh <sha10> <jdk> <mode> <repeats> <pad> <mask>
HERE=$(cd "$(dirname "$0")" && pwd); B=$1; J=$2; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
mkdir -p ~/build-scratch/gav-algo-fuzz "$HERE/out"; D=$(mktemp -d ~/build-scratch/gav-algo-fuzz/run-XXXX); F="$HERE/out/Q-$B-$J-$3-$5-$6.txt"
docker run --rm --name gfuzzQ-$B-$J-$$ --cpuset-cpus 8-9 -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$B/arcadedb-lib:/alib:ro -v "$HERE:/src:ro" \
  eclipse-temurin:$J-jdk java -Xmx2g $X --add-modules=jdk.incubator.vector -cp '/alib/*' /src/GavSeq.java /d/db $3 $4 $5 $6 2>&1 | grep -a --line-buffered -o "RESULT.*" > "$F"
rm -rf "$D"; grep -q "RESULT DONE" "$F" || { echo "INCOMPLETE OUTPUT ($(wc -l < "$F") lines), see $F"; exit 1; }; cat "$F"

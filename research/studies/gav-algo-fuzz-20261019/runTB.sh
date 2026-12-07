# REMOVE WHEN: the Graph Analytical View algo.* differential fuzz candidates (2026-10-19) are filed and verified on their fixes.

# run.sh <sha10> <jdk> <mode> <seedFrom> <seedTo> <txs> <allowRemove 0|1>
CPUS=${CPUS:-8-9}
HERE=$(cd "$(dirname "$0")" && pwd); B=$1; J=$2; M=$3; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
mkdir -p ~/build-scratch/gav-algo-fuzz "$HERE/out"; D=$(mktemp -d ~/build-scratch/gav-algo-fuzz/run-XXXX); F="$HERE/out/T-$B-$J-$M-$4-$5.txt"
docker run --rm --name gfuzz-$B-$J-$$ --cpuset-cpus "$CPUS" -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$B/arcadedb-lib:/alib:ro -v "$HERE:/src:ro" \
  eclipse-temurin:$J-jdk java -Xmx2g -Dburn=$BURN -Dpad=$PAD $X --add-modules=jdk.incubator.vector -cp '/alib/*' /src/GavTrans.java /d/db $M $4 $5 $6 $7 $8 $9 ${10} 2>&1 | grep -a --line-buffered -o "RESULT.*" > "$F"
rm -rf "$D"; grep -q "RESULT DONE" "$F" || { echo "INCOMPLETE OUTPUT ($(wc -l < "$F") lines), see $F"; exit 1; }; grep -E "SUMMARY|COVER" "$F"; grep -c "DIVERGES" "$F"

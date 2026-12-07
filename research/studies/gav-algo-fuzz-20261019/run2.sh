# REMOVE WHEN: the Graph Analytical View degree after a regular edge to a vertex deleted in the same transaction (algo fuzz, 2026-10-19) is filed and verified on its fix.
# run2.sh <sha10> <jdk> <mode SYNCHRONOUS|ASYNCHRONOUS|none> <selfloop 0|1>
CPUS=${CPUS:-8-9}
HERE=$(cd "$(dirname "$0")" && pwd); B=$1; J=$2; shift 2; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
mkdir -p ~/build-scratch/gav-algo-fuzz "$HERE/out"; D=$(mktemp -d ~/build-scratch/gav-algo-fuzz/run-XXXX); F="$HERE/out/GavDegNeg-$B-$J-$(echo "$@" | tr " " "-").txt"
docker run --rm --name gfuzz2-$B-$J-$$ --cpuset-cpus "$CPUS" -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$B/arcadedb-lib:/alib:ro -v "$HERE:/src:ro" \
  eclipse-temurin:$J-jdk java -Xmx2g $X --add-modules=jdk.incubator.vector -cp '/alib/*' /src/GavDegNeg.java /d/db "$@" 2>&1 | grep -a --line-buffered -o "RESULT.*" > "$F"
rm -rf "$D"; grep -q "RESULT DONE" "$F" || { echo "INCOMPLETE OUTPUT ($(wc -l < "$F") lines), see $F"; exit 1; }; cat "$F"

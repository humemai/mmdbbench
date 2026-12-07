# REMOVE WHEN: the Graph Analytical View transient null-node bug (2026-10-19) is fixed or reported and verified.
# runG.sh <sha10> <jdk> <JavaFile> <outname> <jvmprops> <args...>   (CPUS=2-3)
CPUS=${CPUS:-2-3}
HERE=$(cd "$(dirname "$0")" && pwd); B=$1; J=$2; C=$3; N=$4; P=$5; shift 5; X=""; [ "$J" = 25 ] && X="-XX:+UseCompactObjectHeaders"
mkdir -p ~/build-scratch/gav-transient "$HERE/out"; D=$(mktemp -d ~/build-scratch/gav-transient/run-XXXX); F="$HERE/out/G-$N-$B-$J.txt"
docker run --rm --cpuset-cpus "$CPUS" -m 3g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v ~/build-scratch/jars-$B/arcadedb-lib:/alib:ro -v "$HERE:/src:ro" \
  eclipse-temurin:$J-jdk java -Xmx2g ${=P} $X --add-modules=jdk.incubator.vector -cp '/alib/*' /src/$C.java /d/db "$@" 2>&1 | grep -a --line-buffered -E "RESULT|Exception|error:|rror" > "$F"
rm -rf "$D"; grep -q "RESULT DONE" "$F" || { echo "INCOMPLETE ($(wc -l < "$F") lines) $F"; exit 1; }; grep -E "SUMMARY" "$F"; echo transient=$(grep -c "RESULT TRANSIENT" "$F") persistent=$(grep -c PERSISTENT "$F")

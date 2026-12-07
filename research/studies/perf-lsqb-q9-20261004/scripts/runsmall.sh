#!/usr/bin/env bash
# runsmall.sh JAVA_FILE LIB(oct|98a1|path) JDK OUTFILE [args...]: compile (cores 12-15) and run one small Java program
# on cores 6-7 (-m 4g --memory-swap 4g, -Xmx1g), behind the memory guard, database under ~/hunt-work/lsqb-20261004/db.
set -euo pipefail
F=$(readlink -f "$1"); L=$2; JDK=$3; OUT=$4; shift 4; C=$(basename "$F" .java)
W=$HOME/hunt-work/lsqb-20261004
case $L in oct|98a1|ce10|2691) LD=$HOME/build-scratch/hunt-schema/lib-$L ;; *) LD=$L ;; esac
if ls "$LD" | grep -q ha-raft; then echo "REFUSING: ha-raft jar in $LD"; exit 2; fi
T=$(mktemp -d "$W/db/small-XXXXXX"); mkdir -p "$T/cls" "$T/disk"; cp "$F" "$T/"
docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 2g -v "$T:/w" -v "$LD:/alib:ro" -w /w \
  eclipse-temurin:$JDK-jdk javac -nowarn -cp '/alib/*' -d /w/cls "$C.java" 2>&1 | grep -v '^Note' || true
while :; do
  ma=$(awk '/MemAvailable/ {print $2}' /proc/meminfo)
  if [ $(( ma - 4*1024*1024 )) -ge $(( 8*1024*1024 )) ]; then break; fi
  echo "memguard wait MemAvailable_kB=$ma $(date -u +%FT%TZ)" >&2; sleep 60
done
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
set +e
docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 6-7 -m 4g --memory-swap 4g -e HOME=/w -e TZ=UTC -v "$T:/w" \
  -v "$LD:/alib:ro" -w /w/disk eclipse-temurin:$JDK-jdk java -Xmx1g $EXTRA ${JOPTS:-} --add-modules=jdk.incubator.vector \
  --enable-native-access=ALL-UNNAMED -cp '/alib/*:/w/cls' "$C" /w/disk/db "$@" 2>"$T/err.log" | tee "$OUT"
echo "rc=${PIPESTATUS[0]}" >> "$OUT"
grep -E "Exception|Error" "$T/err.log" | grep -v -E "^WARNING|arcadedb.log" | head -8 | sed 's/^/  [stderr] /' || true
rm -rf "$T"

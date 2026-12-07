#!/usr/bin/env bash
# run2.sh LIB(oct|98a1|path) JDK(25|21) DATA(p1000_m20000|...) OUTNAME -- <LsqbQ9 args after dbDir dataDir>
# One container on cores 6-7, -m 4g --memory-swap 4g, -Xmx3g (HEAP overrides), DB under ~/hunt-work/lsqb-20261004/db,
# behind the memory guard (MemAvailable - 4 GiB >= 8 GiB, re-checked every minute), with per-run telemetry
# (scripts/hw.py, including the container's own cgroup memory and CPU pressure) written to out/OUTNAME.hw.json and the program's output to out/OUTNAME.txt.
# Classes are compiled beforehand by compile.sh into ~/hunt-work/lsqb-20261004/cls-<lib>-<jdk>.
set -euo pipefail
L=$1; JDK=$2; DATA=$3; NAME=$4; shift 5
N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/perf-lsqb-q9-20261004
W=$HOME/hunt-work/lsqb-20261004
case $L in oct|98a1|ce10|2691) LD=$HOME/build-scratch/hunt-schema/lib-$L ;; *) LD=$L ;; esac
if ls "$LD" | grep -q ha-raft; then echo "REFUSING: ha-raft jar in $LD"; exit 2; fi
CLS=$W/cls-$(basename "$LD")-$JDK
[ -d "$CLS" ] || { echo "no classes at $CLS (run compile.sh)"; exit 2; }
while :; do
  ma=$(awk '/MemAvailable/ {print $2}' /proc/meminfo)
  if [ $(( ma - 4*1024*1024 )) -ge $(( 8*1024*1024 )) ]; then break; fi
  echo "memguard wait MemAvailable_kB=$ma $(date -u +%FT%TZ)" >&2; sleep 60
done
DBD=$W/db/$NAME; rm -rf "$DBD"; mkdir -p "$DBD" "$W/jfr/$NAME"
python3 "$N/scripts/hw.py" snap > "$W/hw-$NAME.before"
rm -f "$W/hw-$NAME.samples"
CN=lsqbq9-$$-$RANDOM
python3 "$N/scripts/hw.py" sample "$W/hw-$NAME.samples" 2 "$CN" & SAMP=$!
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
set +e
docker run --rm --name "$CN" --user "$(id -u):$(id -g)" --cpuset-cpus 6-7 -m 4g --memory-swap 4g -e HOME=/w -e TZ=UTC \
  -v "$DBD:/w/disk" -v "$W/jfr/$NAME:/w/out" -v "$LD:/alib:ro" -v "$CLS:/cls:ro" -v "$W/data:/data:ro" -w /w/disk \
  eclipse-temurin:$JDK-jdk java -Xmx${HEAP:-3g} $EXTRA ${JOPTS:-} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED \
  -cp '/alib/*:/cls' LsqbQ9 /w/disk/db "/data/$DATA" "$@" > "$N/out/$NAME.txt" 2> "$W/err-$NAME.log"
RC=$?
set -e
kill $SAMP 2>/dev/null || true; wait $SAMP 2>/dev/null || true
python3 "$N/scripts/hw.py" snap > "$W/hw-$NAME.after"
python3 "$N/scripts/hw.py" diff "$W/hw-$NAME.before" "$W/hw-$NAME.after" "$W/hw-$NAME.samples" > "$N/out/$NAME.hw.json"
grep -E "Exception|Error" "$W/err-$NAME.log" | grep -v -E "^WARNING" | head -10 | sed 's/^/  [stderr] /' || true
echo "rc=$RC args: $L $JDK $DATA $*" >> "$N/out/$NAME.txt"
grep -E "^(RESULT|SUMMARY)" "$N/out/$NAME.txt" | tail -40
cat "$N/out/$NAME.hw.json"; echo
rm -rf "$DBD"

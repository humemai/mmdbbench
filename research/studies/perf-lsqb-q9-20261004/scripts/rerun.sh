#!/usr/bin/env bash
# rerun.sh PROGRAM LIB(0bb7|98a1|oct|2691|path) JDK(25|21) NAME [program args after the db dir]
# The re-run of the three upstream drafts on upstream main 0bb737d458 (2026-10-04). One container at a time on cores
# 4-5, -m 3g --memory-swap 3g, -Xmx1g for the small repros and -Xmx2g for LsqbQ9 (HEAP overrides), compiled in the
# same kind of container from the unchanged source, behind the memory guard (MemAvailable - 3 GiB >= 8 GiB before every
# container, re-checked every minute). Per-run telemetry (hw.py with HW_CPUS=4,5): power profile, cpuinfo_avg_freq of
# cores 4-5 every 2 s, package temperature, throttle deltas, and CLOCK_BOOTTIME - CLOCK_MONOTONIC before and after; a
# run during which the machine slept is void and is run again (at most twice).
# PROGRAM is AntiJoinRepro, WhereTwice, MatchNotRepro, or LsqbQ9 (LsqbQ9 args: DATA rounds phases variants; JOPTS env
# for its -D options; its JFR files land in ~/hunt-work/lsqb-20261004/jfr/rerun-NAME).
# Output: out/rerun-0bb737d458/NAME.txt (program stdout, then "rc=..."), NAME.hw.json (telemetry diff).
set -euo pipefail
P=$1; L=$2; JDK=$3; NAME=$4; shift 4
N=$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/perf-lsqb-q9-20261004
W=$HOME/hunt-work/lsqb-20261004
O=$N/out/rerun-0bb737d458; mkdir -p "$O"
case $L in
  0bb7) LD=$W/lib-0bb737d458 ;;
  oct|98a1|2691) LD=$HOME/build-scratch/hunt-schema/lib-$L ;;
  *) LD=$L ;;
esac
if ls "$LD" | grep -q ha-raft; then echo "REFUSING: ha-raft jar in $LD"; exit 2; fi
export HW_CPUS=4,5
guard() {
  while :; do
    ma=$(awk '/MemAvailable/ {print $2}' /proc/meminfo)
    if [ $(( ma - 3*1024*1024 )) -ge $(( 8*1024*1024 )) ]; then break; fi
    echo "memguard wait MemAvailable_kB=$ma $(date -u +%FT%TZ)" >&2; sleep 60
  done
}
LIM=(--cpuset-cpus 4-5 -m 3g --memory-swap 3g)
T=$(mktemp -d "$W/db/rerun-XXXXXX"); mkdir -p "$T/cls" "$T/disk" "$T/out" "$W/jfr/rerun-$NAME"; cp "$N/$P.java" "$T/"
guard
docker run --rm --user "$(id -u):$(id -g)" "${LIM[@]}" -v "$T:/w" -v "$LD:/alib:ro" -w /w \
  eclipse-temurin:$JDK-jdk javac -nowarn -cp '/alib/*' -d /w/cls "$P.java" 2>&1 | grep -v '^Note' || true
[ -f "$T/cls/$P.class" ] || { echo "compile failed"; exit 2; }
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
if [ "$P" = LsqbQ9 ]; then HX=${HEAP:-2g}; DATA=$1; shift; PARGS=("/data/$DATA" "$@"); else HX=${HEAP:-1g}; PARGS=("$@"); fi
for attempt in 1 2 3; do
  rm -rf "$T/disk"; mkdir -p "$T/disk"
  guard
  python3 "$N/scripts/hw.py" snap > "$T/hw.before"
  CN=rerun-$$-$RANDOM
  python3 "$N/scripts/hw.py" sample "$T/hw.samples" 2 "$CN" & SAMP=$!
  set +e
  docker run --rm --name "$CN" --user "$(id -u):$(id -g)" "${LIM[@]}" -e HOME=/w -e TZ=UTC -v "$T:/w" \
    -v "$W/jfr/rerun-$NAME:/w/out" -v "$LD:/alib:ro" -v "$W/data:/data:ro" -w /w/disk \
    eclipse-temurin:$JDK-jdk java -Xmx$HX $EXTRA ${JOPTS:-} --add-modules=jdk.incubator.vector \
    --enable-native-access=ALL-UNNAMED -cp '/alib/*:/w/cls' "$P" /w/disk/db "${PARGS[@]}" > "$O/$NAME.txt" 2> "$T/err.log"
  RC=$?
  set -e
  kill $SAMP 2>/dev/null || true; wait $SAMP 2>/dev/null || true
  python3 "$N/scripts/hw.py" snap > "$T/hw.after"
  python3 "$N/scripts/hw.py" diff "$T/hw.before" "$T/hw.after" "$T/hw.samples" > "$O/$NAME.hw.json"
  echo "rc=$RC program $P lib $L ($(basename "$LD")) jdk $JDK heap $HX args ${PARGS[*]} JOPTS ${JOPTS:-}" >> "$O/$NAME.txt"
  rm -f "$T/hw.samples"
  if grep -q '"slept": true' "$O/$NAME.hw.json"; then
    echo "SLEPT during $NAME (attempt $attempt): void, running again" | tee -a "$O/$NAME.slept.log"; continue
  fi
  break
done
grep -E "Exception|Error" "$T/err.log" | grep -v -E "^WARNING|arcadedb.log" | head -8 | sed 's/^/  [stderr] /' || true
cp "$T/err.log" "$W/err-rerun-$NAME.log"
rm -rf "$T"

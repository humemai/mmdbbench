#!/usr/bin/env bash
# crash.sh ROUNDS [JDK]: CrashLifecycle (write, kill -9, verify) on both arms, arms alternating per round (base, new, new, base, ...). Cores 6-7, container 4g, same
# memory gate as run1.sh. Output out/crash-recovery/CrashLifecycle.rK.<arm>-<jdk>.txt (verify stdout, canon.py form); the writer log goes to .write. Run under taskset -c 10-11.
set -u
while [ -e "$HOME/build-scratch/.laptop-quiet" ]; do sleep 60; done
S=$(cd "$(dirname "$0")" && pwd); H=$HOME/build-scratch; SRC=$S/../crash-recovery-20261010
ROUNDS=${1:-4}; JDK=${2:-25}
declare -A LIB=([base]=$H/jars-f06711687a/arcadedb-lib [new]=$H/jars-af98f36528/arcadedb-lib)
mkdir -p "$S/out/crash-recovery" "$HOME/hunt-work/sweep-af98/crash"
gate() { local a; for i in $(seq 1 60); do a=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo); [ $((a - 4)) -ge 8 ] && return 0; sleep 60; done; return 1; }
EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
for round in $(seq 1 "$ROUNDS"); do
  ORDER=${ARMS:-new}
  for arm in $ORDER; do
    OB=$S/out/crash-recovery/CrashLifecycle.r$round.$arm-$JDK; [ -s "$OB.txt" ] && continue
    lib=${LIB[$arm]}; W=$HOME/hunt-work/sweep-af98/crash/$arm-$round; rm -rf "$W"; mkdir -p "$W"
    gate || { echo "# SKIPPED: memory gate" > "$OB.txt"; continue; }
    name=sweep-af98-crash-$arm-$round-$$
    jvm=(-n 19 java -Xmx2g $EXTRA -Darcadedb.txWalFlush=2 --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp '/al/*')
    common=(--cpuset-cpus 14-15 -m 4g --memory-swap 4g --user "$(id -u):$(id -g)" -w /db -e HOME=/tmp -v "$lib:/al:ro" -v "$SRC:/src:ro" -v "$W:/db" --entrypoint nice)
    docker rm -f -v "$name" >/dev/null 2>&1
    docker run -d --name "$name" "${common[@]}" eclipse-temurin:$JDK-jdk "${jvm[@]}" /src/CrashLifecycle.java write /db/d > /dev/null
    for i in $(seq 1 300); do docker logs "$name" 2>&1 | grep -q READY-TO-KILL && break; sleep 1; done
    sleep $((8 + round * 3))
    docker kill -s KILL "$name" > /dev/null
    docker logs "$name" 2>&1 | grep "^WM " | tail -1 | awk '{print $2}' > "$W/wm"; wm=$(cat "$W/wm")
    docker logs "$name" 2>&1 | grep -c "^WM " > "$OB.write"
    t0=$(date +%s)
    timeout 900 docker run --rm --name "$name-v" "${common[@]}" eclipse-temurin:$JDK-jdk "${jvm[@]}" /src/CrashLifecycle.java verify /db/d "$wm" > "$W/out.log" 2> "$W/err.log"; rc=$?
    { echo "# arm $arm round $round jdk $JDK lib $(basename "$(dirname "$lib")")/$(basename "$lib") | source: CrashLifecycle.java | watermark $wm | verify wall $(( $(date +%s) - t0 )) s"; echo "# exit $rc"; cat "$W/out.log"; } > "$OB.txt"
    cp "$W/err.log" "$OB.stderr"
    python3 -I "$S/canon.py" "$OB.txt"
    docker rm -f -v "$name" >/dev/null 2>&1; rm -rf "$W"
    echo "$(date +%T) crash $arm r$round jdk$JDK wm=$wm rc=$rc"
  done
done
echo CRASH-DONE

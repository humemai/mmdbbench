#!/usr/bin/env bash
# run1.sh CORES NICE JAVA_FILE JDK OUT_BASE MOUNTS... -- program args...
# One container, one JVM, as regression-sweep-fd407f1bc0-20261009/run1.sh (same javac/java invocation, JDK 25 + CompactObjectHeaders) with: cpuset = CORES (timing: 6-7, correctness: 14-15 with NICE 19),
# the Src dir mounted for Util.java, a data dir mounted at /data (ro), the program's db dir mounted at /w/db, MemAvailable-MEM >= 8 GiB gate, pause while ~/build-scratch/.laptop-quiet exists.
# Env: XMX MEM TMO LIB DATA GTDIR DBDIR(host dir mounted at /w/db) PRE (a shell snippet run first, e.g. noise check)
# The literal args @DB@ -> /w/db, @GT@ -> /gt.
set -u
CORES=$1; NICE=$2; F=$(readlink -f "$3"); JDK=$4; OB=$5; shift 5
S=$(cd "$(dirname "$0")" && pwd)
LD=${LIB:-$HOME/build-scratch/jars-89100cb279/arcadedb-lib}
XMX=${XMX:-4g}; MEM=${MEM:-5g}; TMO=${TMO:-3600}; DATA=${DATA:-$HOME/bench-data/dense1m}; GTDIR=${GTDIR:-$S/gt}
C=$(basename "$F" .java); MEMG=$(( ${MEM%[gm]} )); case $MEM in *m) MEMG=$(( MEMG/1024+1 ));; esac
Q=$HOME/build-scratch/.laptop-quiet
while [ -e "$Q" ]; do echo "run1: $Q present, waiting" >&2; sleep 60; done
deadline=$(( $(date +%s) + 7200 ))
while :; do a=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo); [ $(( a - MEMG*1024 )) -ge 8192 ] && break
  [ "$(date +%s)" -ge "$deadline" ] && { echo "# SKIPPED: memory gate" > "$OB.txt"; exit 125; }
  echo "run1: MemAvailable ${a} MB, waiting a minute" >&2; sleep 60; done
MEMA=$a
W=$HOME/build-scratch/scaling-20261011; mkdir -p "$W/tmp" "$(dirname "$OB")"
T=$(mktemp -d "$W/tmp/run-XXXXXX"); mkdir -p "$T/cls" "$T/src"; cp "$S"/src/*.java "$T/src/"
DB=${DBDIR:-$T/db}; mkdir -p "$DB"
NAME=scaling-$$-$RANDOM
trap 'docker kill $NAME >/dev/null 2>&1; rm -rf "$T"; exit 124' TERM INT
EJ=$(ls "$LD"/arcadedb-engine-*.jar | grep -v -E 'sources|tests' | head -1)
STAMP=$(unzip -p "$EJ" com/arcadedb/arcadedb.properties | grep -E '^(version|buildNumber)' | tr '\n' ' ')
IMG=eclipse-temurin:$JDK-jdk; EXTRA=""; [ "$JDK" = 25 ] && EXTRA="-XX:+UseCompactObjectHeaders"
PA=(); for x in "$@"; do PA+=("${x//@GT@//gt}"); PA[-1]="${PA[-1]//@DB@//w/db}"; done
RUN=(docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus "$CORES" -m "$MEM" --memory-swap "$MEM" -e HOME=/w -v "$T:/w" -v "$DB:/w/db" -v "$LD:/alib:ro" -v "$DATA:/data:ro" -v "$GTDIR:/gt" -w /w)
# idle share of the run's cores over 2 s before the run (noise record)
idle() { python3 - "$CORES" <<'PY'
import sys,time
cs=[]
for p in sys.argv[1].split(','):
    a,_,b=p.partition('-'); cs+=list(range(int(a),int(b or a)+1))
def rd():
    d={}
    for l in open('/proc/stat'):
        t=l.split()
        if t[0].startswith('cpu') and t[0]!='cpu' and int(t[0][3:]) in cs:
            v=list(map(int,t[1:])); d[t[0]]=(v[3]+v[4],sum(v))
    return d
a=rd(); time.sleep(2); b=rd()
print(" ".join("%s idle=%.0f%%"%(k,100*(b[k][0]-a[k][0])/max(1,b[k][1]-a[k][1])) for k in sorted(b)))
PY
}
NOISE=$(idle); LOAD=$(cut -d' ' -f1-3 /proc/loadavg)
HDR="# engine jar stamp: $STAMP| lib: $(basename "$(dirname "$LD")")/$(basename "$LD") | image: $IMG | flags: -Xmx$XMX $EXTRA ${JVMFLAGS:-} | mem: $MEM | cpuset $CORES nice $NICE | MemAvailable before: ${MEMA} MB | pre-run idle: $NOISE | loadavg $LOAD | args: ${PA[*]} | source: $C.java sha256 $(sha256sum "$F" | cut -c1-16) | start $(date -Is)"
nice -n "$NICE" "${RUN[@]}" --name "$NAME-c" "$IMG" javac -nowarn -cp "/alib/*" -d /w/cls /w/src/Util.java /w/src/$C.java > "$T/javac.log" 2>&1
# shellcheck disable=SC2086
nice -n "$NICE" timeout "$TMO" "${RUN[@]}" --name "$NAME" "$IMG" java -Xmx$XMX $EXTRA ${JVMFLAGS:-} --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED -cp "/alib/*:/w/cls" "$C" "${PA[@]}" > "$T/out.log" 2> "$T/err.log"
RC=$?
[ $RC = 124 ] && docker kill "$NAME" >/dev/null 2>&1
{ echo "$HDR"; echo "# exit $RC"; echo "# end $(date -Is)"; cat "$T/out.log"; } > "$OB.txt"
{ echo "$HDR"; echo "# exit $RC"; echo "## javac"; cat "$T/javac.log"; echo "## stdout"; cat "$T/out.log"; echo "## stderr"; cat "$T/err.log"; } > "$OB.raw"
{ echo "$HDR"; grep -E "Exception|Error|SEVER|WARN" "$T/err.log" | grep -v -E "^WARNING: (A restricted|Use --enable|Restricted methods|java.lang.System::load|sun.misc|Please consider|Using incubator)|terminally deprecated|polyglot engine uses a fallback" || true; } > "$OB.stderr"
rm -rf "$T"
exit $RC

#!/usr/bin/env bash
# REMOVE WHEN: the lookup regression is bisected or ruled out (README in this folder). UNTIMED SCREEN, not a finding.
# Run INSIDE quiet_build (scope, cores 14,15). 5 runs of WatchProbe `lookup 200000` per jar set, round-robin over shas.txt order.
# Round 0 = smoke (1 run per sha; a sha without RESULT lines ends the script nonzero before the rounds). Rounds 1..N = the screen.
# Output: out/<sha>.<k>.txt (stdout RESULT/CHECK/# lines), out/<sha>.<k>.stderr (all of stderr, unfiltered), out/summary.txt (summarize.py at the end).
# Exit: 0 done; 1 smoke failed; 4 three runs in a row without a RESULT line. Last line of the log: SCREEN-DONE rc=<n>.
set -u
H=$(cd "$(dirname "$0")" && pwd); OUT=$H/out; NR=${NR:-5}; JAVA=${JAVA:-/usr/lib/jvm/java-25-openjdk-amd64/bin/java};
WORK=$HOME/build-scratch/lookup-screen-work; mkdir -p "$OUT" "$WORK"
trap 'rc=$?; rm -rf "$WORK"/db "$WORK"/cls; echo "SCREEN-DONE rc=$rc"' EXIT
SHAS=$(grep -v '^#' "$H/shas.txt" | awk '{print $2}')
cpof() { local j; for j in "$1"/*.jar; do case "${j##*/}" in *ha-raft*) ;; *) printf '%s:' "$2/${j##*/}";; esac; done; }   # classpath without ha-raft jars
libdir() { local d; for d in "$HOME/build-scratch/jars-$1/arcadedb-lib" "$HOME/build-scratch/tb-lib/$1/arcadedb-lib"; do [ -d "$d" ] && { echo "$d"; return 0; }; done; return 1; }
echo "$(date '+%F %T') screen start: $($JAVA -version 2>&1 | head -1), cores 14,15 (taskset), Xmx2g, lookup 200000, NR=$NR"
for s in $SHAS; do L=$(libdir "$s") || { echo "no jar set for $s"; exit 1; }
  ls "$L" | grep -qi 'ha-raft' && echo "note: $s lib has an ha-raft jar; left off the classpath (embedded probe, the other sets have none)"
  # the host JDK 25 is a JRE (no javac): compile in the temurin 25 container as run1.sh does (short, 1 GB, cores 14,15), run on the host JRE
  mkdir -p "$WORK/cls/$s"; docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus 14,15 -m 1g --memory-swap 1g -e HOME=/w -v "$WORK/cls/$s:/o" -v "$L:/alib:ro" -v "$H:/h:ro" -w /o eclipse-temurin:25-jdk javac -nowarn -cp "$(cpof "$L" /alib)" -d /o /h/WatchProbe.java || { echo "javac failed for $s"; exit 1; }
  echo "jar $s $(ls "$L"/arcadedb-engine-*.jar | grep -vE 'sources|tests' | head -1 | xargs sha256sum | cut -c1-16)"; done
EMPTY=0
one() { local s=$1 k=$2 f=$OUT/$1.$2 L; L=$(libdir "$s"); [ -s "$f.txt" ] && grep -q '^RESULT' "$f.txt" && return 0
  rm -rf "$WORK/db"
  { echo "# jar set $L | $($JAVA -version 2>&1 | head -1) | -Xmx2g -XX:+UseCompactObjectHeaders | taskset 14,15 | lookup 200000"; } > "$f.txt"
  timeout 600 taskset -c 14,15 "$JAVA" -Xmx2g -XX:+UseCompactObjectHeaders --add-modules=jdk.incubator.vector --enable-native-access=ALL-UNNAMED \
    -cp "$(cpof "$L" "$L")$WORK/cls/$s" WatchProbe "$WORK/db" lookup 200000 > "$f.out" 2> "$f.stderr"; local rc=$?
  { echo "# exit $rc"; cat "$f.out"; } >> "$f.txt"; rm -f "$f.out"
  if grep -q '^RESULT' "$f.txt"; then EMPTY=0; echo "$(date +%T) $s run $k ok"; return 0; fi
  EMPTY=$((EMPTY + 1)); echo "$(date +%T) $s run $k: no RESULT line (rc $rc, see out/$s.$k.stderr), $EMPTY in a row"; mv "$f.txt" "$f.empty"
  [ "$EMPTY" -ge 3 ] && { echo "3 runs in a row without RESULT lines: stop"; exit 4; }; return 1; }
echo "== smoke (round 0)"
for s in $SHAS; do one "$s" 0 || { echo "smoke failed for $s: stop"; exit 1; }; done
for k in $(seq 1 "$NR"); do echo "== round $k"; for s in $SHAS; do one "$s" "$k"; done; done
python3 "$H/summarize.py" "$OUT" | tee "$OUT/summary.txt"

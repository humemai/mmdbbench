#!/usr/bin/env bash
# REMOVE WHEN: the verdict of the allocation study of PR ArcadeData/arcadedb#11324 is posted on issue #11323 and recorded in DECISIONS.md (README in this folder); delete this folder and the two jar dirs then (if no other study pins them).
# run_alloc.sh smoke|run: the untimed allocation study of PR 11324 (README). smoke = 1 fresh JVM per arm per JDK (4 runs, OUT = smoke/), run = 6 fresh JVMs per arm per JDK (24 runs, OUT = run/).
# Per JDK (25 first, then 21), for k = 1..K: arm A (first parent efe93a598d) then arm B (merge 74536eb676), so A,B,A,B,... Each run is one container (run1-nowait.sh: the probe is compiled inside the image of the JDK that runs it).
# MEASURE 0, cores 14,15 (CORES), -Xmx2g, container 3g, nice 19, no timing is read, no timed lock. The only gates: the memory gate of run1 (MemAvailable - 3 GiB >= 8 GiB, waits GATE_WAIT s, default 1800 here) and the checks below.
# Checks before any run: SHA256SUMS of this folder (frozen files), identity.sh check ab (jars), each arm's engine stamp, uv present; mode run also needs smoke.OK, written by `score.py smoke` after a passing smoke on the same SHA256SUMS and README.md bytes.
# Resumable: a finished run file (exit 0 and a Cypher figure line) is kept. A run that fails or has no figure is redone up to 3 times, then exit 1 (exit 4 when it exited 0 without a figure line three times: empty-run guard).
# Exit: 0 = scored (smoke: SMOKE OK; run: verdict written, even NOT VERIFIED; INVALID exits 1), 1 = run failed 3 times / score said INVALID, 2 = jars, stamp, uv or smoke gate, 4 = empty runs, 64 = usage.
set -u
H=$(cd "$(dirname "$0")" && pwd); cd "$H" || exit 1; . "$H/env.sh" || exit 1
MODE=${1:-}; case $MODE in smoke) K=1;; run) K=6;; *) echo "usage: run_alloc.sh smoke|run"; exit 64;; esac
OUT=$H/$MODE; mkdir -p "$OUT" || exit 1
N=200000; W=300000; NQ=100000; R=5   # n vertices, warm-up lookups, lookups per window, windows: pre-registered in the README, checked by score.py from every run header
CORES=${CORES:-14-15}; GATE_WAIT=${GATE_WAIT:-1800}
UV=${UV:-$(command -v uv 2> /dev/null || echo "$HOME/.local/bin/uv")}; [ -x "$UV" ] || { echo "uv not found ($UV): set UV=<path>"; exit 2; }
( cd "$H" && sha256sum -c --quiet SHA256SUMS ) || { echo "a frozen file changed (SHA256SUMS): stop"; exit 1; }
if [ "$MODE" = run ]; then
  [ -s "$H/smoke.OK" ] || { echo "no smoke.OK: the smoke (run_alloc.sh smoke) must pass first"; exit 2; }
  [ "$(sed -n 's/^SHA256SUMS //p' "$H/smoke.OK")" = "$(sha256sum < SHA256SUMS | cut -c1-64)" ] || { echo "SHA256SUMS changed since the smoke passed: rerun the smoke"; exit 2; }
  [ "$(sed -n 's/^README.md //p' "$H/smoke.OK")" = "$(sha256sum < README.md | cut -c1-64)" ] || { echo "README.md changed since the smoke passed: rerun the smoke"; exit 2; }
fi
engine() { ls "$1"/arcadedb-engine-*.jar | grep -vE 'sources|tests' | head -1; }
stamp_ok() { unzip -p "$(engine "$1")" com/arcadedb/arcadedb.properties | grep -E '^buildNumber' | grep -q "$2"; }
[ -d "$JARS_A" ] && [ -d "$JARS_B" ] || { echo "a jar dir is missing ($JARS_A, $JARS_B)"; exit 2; }
stamp_ok "$JARS_A" "$FULL_A" || { echo "engine stamp of $JARS_A does not name $FULL_A"; exit 2; }
stamp_ok "$JARS_B" "$FULL_B" || { echo "engine stamp of $JARS_B does not name $FULL_B"; exit 2; }
ls "$JARS_A" "$JARS_B" | grep -qi 'ha-raft' && { echo "an ha-raft jar is in a library: refusing"; exit 2; }
bash "$H/identity.sh" check ab || { echo "identity.sh refused (arm identity): stop"; exit 2; }
PIN="$(sha256sum "$ENGINE_A" | cut -c1-64) A $SHA_A
$(sha256sum "$ENGINE_B" | cut -c1-64) B $SHA_B"
if [ -s "$OUT/jars.sha" ]; then [ "$(cat "$OUT/jars.sha")" = "$PIN" ] || { echo "pinned jar changed since the first run: stop (OUT/jars.sha)"; exit 1; }; else echo "$PIN" > "$OUT/jars.sha"; fi
printf 'mode %s K %s: A %s (%s) B %s (%s)\ncores %s; %s; %s\nstarted %s\n' "$MODE" "$K" "$SHA_A" "$JARS_A" "$SHA_B" "$JARS_B" "$CORES" "$(uname -r)" "$(grep -m1 'model name' /proc/cpuinfo)" "$(date -Is)" >> "$OUT/arms.info"
EMPTY=0
one() { local jdk=$1 arm=$2 k=$3 lib f tries=0; f=$OUT/jdk$jdk/$arm.$k
  if [ "$arm" = A ]; then lib=$(dirname "$ENGINE_A"); else lib=$(dirname "$ENGINE_B"); fi
  mkdir -p "$OUT/jdk$jdk" || return 1
  while :; do
    if grep -q '^# exit 0' "$f.txt" 2> /dev/null && grep -q '^RESULT Cypher lookup bytes per op ' "$f.txt"; then return 0; fi
    [ "$tries" -ge 3 ] && { echo "$(date +%T) jdk$jdk $arm run $k failed 3 times: stop"; [ "$EMPTY" -ge 3 ] && exit 4; exit 1; }
    tries=$((tries + 1)); rm -f "$f".txt "$f".raw "$f".stderr
    printf '%s\t%s\t%s\t%s\t%s\n' "$(date +%s)" "$jdk" "$arm" "$k" "$tries" >> "$OUT/order.tsv"
    ( export CORES NICE=19 XMX=2g MEM=3g TMO=600 GATE_WAIT; "$H/run1-nowait.sh" "$H/AllocProbe.java" "$lib" "$jdk" "$f" "$N" "$W" "$NQ" "$R" > /dev/null 2>&1 )
    if grep -q '^# exit 0' "$f.txt" 2> /dev/null && ! grep -q '^RESULT Cypher lookup bytes per op ' "$f.txt"; then EMPTY=$((EMPTY + 1)); mv "$f.txt" "$f.empty.$EMPTY"; else EMPTY=0; fi
    grep -q '^# exit 0' "$f.txt" 2> /dev/null && echo "$(date +%T) jdk$jdk $arm run $k done" || { echo "$(date +%T) jdk$jdk $arm run $k failed (try $tries), redo in 60 s"; sleep 60; }
  done; }
for JDK in 25 21; do for k in $(seq 1 "$K"); do one "$JDK" A "$k" && one "$JDK" B "$k" || exit 1; done; done
if [ "$MODE" = smoke ]; then "$UV" run --no-project python -I "$H/score.py" smoke "$H" "$OUT"; exit $?; fi
"$UV" run --no-project python -I "$H/score.py" score "$H" "$OUT" && echo ALLDONE

#!/usr/bin/env bash
# diag-round0.sh (2026-10-29): what round 0 of `cypherindexedcount jdk25` really runs in run_ab.sh, for both sides (old = A, new = B), output KEPT in out-diag/round0-<side>.{txt,raw,stderr}
# plus out-diag/round0-<side>.runner.log (the runner's own stdout/stderr, which run_ab.sh sends to /dev/null) and out-diag/round0-fields.txt (the parsed figures.tsv row).
# It parses the figures.tsv row with the SAME `IFS=$'\t' read -r` line as run_ab.sh (line 53), so a field shift (tab is IFS whitespace: an empty args column collapses) is reproduced, not assumed.
# Runner: diag-run1.sh (run1.sh with only the quiet-flag path changed; the MEASURE job holds ~/build-scratch/.laptop-quiet and run1.sh would wait on it forever). Otherwise the env of one(): CORES NICE=0 XMX MEM TMO GATE_WAIT=1800, ENVS, "$RUNNER" "$PROG" "$lib" "$JDK" "$f" $ARGS.
# MEASURE 1 job: starts docker itself (javac + java in eclipse-temurin:25-jdk); do not run it by hand outside the queue.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/sweep.env"; R=$(dirname "$H"); SW=$R/regression-sweep-66e6cadca0-20261021
SET=cypherindexedcount; JDK=25; CORES=${CORES:-6,7}; OD=$H/out-diag; mkdir -p "$OD"
while IFS=$'\t' read -r SET_ RMODE JDKS PROGREL ARGS ENVSTR RUNKIND N0 WANT NMAX TMO XMX MEM OKRE KEYRE COLS; do
  [ "$SET_" = "$SET" ] || continue
  [ "$ARGS" = - ] && ARGS=""; case $PROGREL in @/*) PROG=$H/${PROGREL#@/};; *) PROG=$R/$PROGREL;; esac
  IFS=';' read -ra ENVS <<< "$ENVSTR"; if [ "$RUNKIND" = wrap ]; then RUNNER=$SW/wrap.sh; else RUNNER=$SW/run1.sh; fi
  break
done < "$H/figures.tsv"
[ "${SET_:-}" = "$SET" ] || { echo "no $SET row in figures.tsv"; exit 3; }
RUNNER_USED=$H/diag-run1.sh
{ echo "SET=$SET RMODE=$RMODE JDKS=$JDKS PROGREL=$PROGREL"; echo "ARGS=[$ARGS] ENVSTR=[$ENVSTR] RUNKIND=[$RUNKIND] N0=[$N0] WANT=[$WANT] NMAX=[$NMAX]"; echo "TMO=[$TMO] XMX=[$XMX] MEM=[$MEM] OKRE=[$OKRE] KEYRE=[$KEYRE] COLS=[$COLS]"
  echo "PROG=$PROG RUNNER(real)=$RUNNER RUNNER(used)=$RUNNER_USED ENVS=(${ENVS[*]:-})"; } > "$OD/round0-fields.txt"
cat "$OD/round0-fields.txt"
for arm in old new; do
  if [ "$arm" = old ]; then S=$A_SHA; else S=$B_SHA; fi
  lib=$HOME/build-scratch/jars-$S/arcadedb-lib; [ -d "$lib" ] || lib=$HOME/build-scratch/tb-lib/$S/arcadedb-lib
  f=$OD/round0-$arm; rm -f "$f".txt "$f".raw "$f".stderr "$f".runner.log
  ( export CORES NICE=0 XMX=$XMX MEM=$MEM TMO=$TMO GATE_WAIT=1800
    for kv in "${ENVS[@]}"; do [ "$kv" = - ] || export "$kv"; done
    echo "cmd: $RUNNER_USED $PROG $lib $JDK $f $ARGS" > "$f.runner.log"
    # shellcheck disable=SC2086
    bash "$RUNNER_USED" "$PROG" "$lib" "$JDK" "$f" $ARGS >> "$f.runner.log" 2>&1 )
  rc=$?
  echo "== $arm ($S): runner rc=$rc"; cat "$f.runner.log"
  head -n 3 "$f.txt" 2>/dev/null | cut -c1-400
  grep -a -E "^# exit|Exception|Error|invalid|SKIPPED" "$f.raw" 2>/dev/null | head -8
  grep -a -m1 '^# exit' "$f.txt" 2>/dev/null || echo "# exit (no .txt written; runner rc=$rc)"
done

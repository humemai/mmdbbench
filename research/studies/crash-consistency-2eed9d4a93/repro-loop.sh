#!/usr/bin/env bash
# REMOVE WHEN: the candidates of the 2026-10-17 crash-consistency hunt are filed or dropped.
# repro-loop.sh FILE.java JDK PREFIX RUNS SECS [extra program args]: run a standalone reproduction RUNS times; prints one RESULT line each; counts BAD.
S=$(cd "$(dirname "$0")" && pwd); F=$1; J=$2; P=$3; N=$4; SECS=$5; shift 5
for i in $(seq 1 "$N"); do "$S/run-repro.sh" "$F" "$J" "$P-$i" "$SECS" "$@" | grep RESULT | sed "s/^/$P-$i: /"; done | tee -a "$S/out/repro.log"
echo "$P: $(grep -c BAD "$S/out/repro.log" | head -1) cumulative BAD lines in repro.log (see lines for $P)" >> "$S/out/repro.log"

#!/usr/bin/env bash
# run-all.sh JARS_DIR TAG: the three checks of the #10793 verification against one engine library; output in out/TAG/ and out/TAG.txt; exit 1 on any FAIL.
# Run from the MEASURE lane (MEASURE 1: alone). TAG = before-1993631cad or after-<sha10>.
set -u
J=$1; T=$2; H=$(cd "$(dirname "$0")" && pwd); O=$H/out/$T; mkdir -p "$O"; rc=0
{ echo "=== engine library $J ($(grep -m1 '^commit' "$J/../BUILD-INFO.txt" 2>/dev/null)) tag $T $(date -u +%FT%TZ)"
  for n in 10712 10741 10747; do echo "=== $n"; bash "$H/run-$n.sh" "$J" "$O" || { rc=1; echo "run-$n rc=1"; }; done
  echo "=== done $(date -u +%FT%TZ) rc=$rc"; } > "$H/out/$T.txt" 2>&1
[ "$rc" -eq 0 ]

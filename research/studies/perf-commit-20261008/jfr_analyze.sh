#!/usr/bin/env bash
# jfr_analyze.sh NAME: JfrTool (host JDK 25, cores 8-11, untimed) over jfr/NAME.jfr -> out/jfr-NAME.txt
H=$(dirname "$(readlink -f "$0")"); f="$H/jfr/$1.jfr"; o="$H/out/jfr-$1.txt"
J() { taskset -c 8-11 java -Xmx1500m $H/src/JfrTool.java none $f "$@"; }
{ echo "== $(date -u +%FT%TZ) $1"
  for fr in TransactionContext.commit1stPhase LocalBucket.compressPage LocalBucket.compressPageInternal TransactionContext.commit2ndPhase LocalDatabase.command; do J children $fr; done
  J incl LocalDatabase.commit TransactionContext.commit1stPhase TransactionContext.commit2ndPhase LocalBucket.compressPage LocalBucket.packedContentEnd TransactionIndexContext.commit TransactionManager.writeTransactionToWAL PageManager.updatePages LocalDatabase.query LocalDatabase.command ImmutablePage.modify CachedPage.useAsMutable TransactionContext.getPageToModify PageManager.getCachedPage
} 2>&1 | grep -E "^(TOOL|==)" > "$o"

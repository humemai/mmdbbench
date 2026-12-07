#!/usr/bin/env bash
# ab-bisect2.sh: the signal is absent at d665a0728d and present at 89100cb279. Adjacent pairs inside that range (MinMaxSql, JDK 25, 12 rounds):
#   e0320768d6 (merge of #9574, the star count / self-loop work) against 89100cb279 (merge of #9601, count push-downs take predicates), and fd407f1bc0 against e0320768d6.
S=$(cd "$(dirname "$0")" && pwd); R=$S/..
export GATE_C=65
OLDLIB=$HOME/build-scratch/jars-e0320768d6/arcadedb-lib XMX=3g MEM=4g TMO=1800 "$S/ab_run.sh" run1 minmax-bis-e0320768d6-vs-head 25 12 "$R/minmax-sql/MinMaxSql.java" 1000000
NEWLIB=$HOME/build-scratch/jars-e0320768d6/arcadedb-lib XMX=3g MEM=4g TMO=1800 "$S/ab_run.sh" run1 minmax-bis-e0320768d6 25 12 "$R/minmax-sql/MinMaxSql.java" 1000000
"$S/cleanup_sweep.sh"; echo ABBISECT2-DONE

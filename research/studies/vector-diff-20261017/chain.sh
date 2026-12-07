#!/usr/bin/env bash
# chain.sh : the full matrix on main/JDK25, then short matrices on main/JDK21, 26.10.2/JDK25, 26.10.2/JDK21
D=$(cd "$(dirname "$0")" && pwd); M=~/build-scratch/jars-a759246daa/arcadedb-lib; R=~/build-scratch/jars-e5040d0339/arcadedb-lib
"$D/matrix.sh" $M 25 m25
"$D/matrix.sh" $M 21 m21 short
"$D/matrix.sh" $R 25 r25 short
"$D/matrix.sh" $R 21 r21 short
echo done > "$D/out/chain.done"

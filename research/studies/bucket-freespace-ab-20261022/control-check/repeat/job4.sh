#!/usr/bin/env bash
# REMOVE WHEN: the bucket-freespace-ab study is finished. Runs GatherThrottleRepro on the d9faba8ca3 jars (arm M) and the pre-#10577 engine (arm A). stderr NOT filtered.
set -u; C=$(cd "$(dirname "$0")" && pwd); L=$HOME/build-scratch/jars-d9faba8ca3/arcadedb-lib; PIN=$C/../../pin
for fr in 0.1 0.2 0.3; do
  echo "== M main d9faba8ca3 frac $fr"; java -Xmx4g -cp "$L/arcadedb-engine-26.11.1-SNAPSHOT.jar:$L/*" "$C/java/GatherThrottleRepro.java" 400000 $fr 2>&1
  echo "== A 564fcc964f frac $fr"; java -Xmx4g -cp "$(ls $PIN/engine-A/arcadedb-engine-*.jar):$L/*" "$C/java/GatherThrottleRepro.java" 400000 $fr 2>&1
done
echo "JOB DONE $(date -Is)"

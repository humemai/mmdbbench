#!/usr/bin/env bash
S=/tmp/claude-1000/-home-tk-repos-humemai/c98c887b-464e-493e-93b6-f187fc0f809b/scratchpad/pqodd; W=$(ls $BUILD_SCRATCH/sync-7f65a6e642/arcadedb_embedded-*.whl | head -1); cd $S
run() { N=100000 NOBGN=$3 timeout 1800 uv run -q --no-project --python 3.12 --with numpy --with "$W" python -I $S/probe.py $1 $2 $S/db100k-$2$3 > $S/100k-$1-$2$3.log 2>&1; }
for v in "PRODUCT" "PRODUCT 1" "NONE"; do set -- $v; run build $1 $2; run reopen $1 $2; run reopen $1 $2; mv $S/100k-reopen-$1$2.log $S/100k-reopen2-$1$2.log 2>/dev/null; done
echo ODD100K-DONE

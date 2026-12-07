#!/usr/bin/env bash
# REMOVE WHEN: the candidates of the 2026-10-17 crash-consistency hunt are filed or dropped.
S=$(cd "$(dirname "$0")" && pwd); cd "$S"
./repro-loop.sh repro/StaleKeyEntry.java 25 sk25u 8 40 1; ./repro-loop.sh repro/StaleKeyEntry.java 21 sk21u 8 40 1; ./repro-loop.sh repro/StaleKeyEntry.java 25 sk25n 8 40 0; echo REPRO-ALL-DONE >> out/repro.log
./matrix3.sh tsk 3 25 "default 1" "ts" "1 2 4"; CLS=cls4 BIG=40 ./matrix3.sh big 2 25 "default 1" "doc" "2 4"; CLS=cls4 BIG=20 ./matrix3.sh big 2 25 "default 1" "graph graphg" "2 4"; CLS=cls4 VINS=0.5 ./matrix3.sh vch 2 25 "default 1" "vec" "2 4"

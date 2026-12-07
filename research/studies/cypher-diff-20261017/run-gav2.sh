#!/usr/bin/env bash
# REMOVE WHEN: see run-gav.sh. The view differential on #10432's head d576456843 (SYNCHRONOUS) and on main 58e00054b1 (ASYNCHRONOUS).
cd "$(dirname "$0")"; SHA=d576456843 MODE=SYNCHRONOUS ./run-gav.sh > gav-d576456843.log 2>&1; SHA=58e00054b1 MODE=ASYNCHRONOUS ./run-gav.sh > gav-58e00054b1-async.log 2>&1; echo GAV2-DONE

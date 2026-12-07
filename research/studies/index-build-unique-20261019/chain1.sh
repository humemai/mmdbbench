#!/bin/bash
# REMOVE WHEN: the unique-string-key CREATE INDEX slowdown (2026-10-19) is filed or dropped.
cd "$(dirname "$0")"
for cfg in "UNIQUE DEFAULT" "UNIQUE SORTED" "NOTUNIQUE DEFAULT" "NOTUNIQUE SORTED"; do ./run.sh 14ce29fb67 2000000 $cfg 200; done
for cfg in "UNIQUE DEFAULT" "UNIQUE SORTED" "NOTUNIQUE DEFAULT" "NOTUNIQUE SORTED"; do ./run.sh 14ce29fb67 4000000 $cfg 200; done

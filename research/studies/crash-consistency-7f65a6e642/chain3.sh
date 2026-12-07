#!/usr/bin/env bash
# REMOVE WHEN: the candidates of the 2026-10-17 crash-consistency hunt are filed or dropped.
S=$(cd "$(dirname "$0")" && pwd); cd "$S"
until grep -q "MATRIX3 vch DONE" out/matrix.log; do sleep 30; done
CLS=cls4 ./matrix3.sh f2 2 25 "2" "doc graph graphg vec ts" "4"

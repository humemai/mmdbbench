#!/usr/bin/env bash
# Humem Ops drill study (humem-ops#252, #429): harmless. It sleeps 100 seconds and writes one row. It is not a measurement and uses no data.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p ab
sleep 100
printf 'drill-harmless-long\t%s\ttmpdir=%s\n' "$(date -Is)" "${TMPDIR:-unset}" >> ab/ab.txt
echo "drill-harmless-long done"

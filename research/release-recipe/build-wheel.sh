#!/bin/bash
set -uo pipefail
REL=$BUILD_SCRATCH/release-26101
cd $REL/repo/bindings/python
CI=1 PATH=$BUILD_SCRATCH/release-rehearsal-26101/shim:$PATH taskset -c 4-5 ./scripts/build.sh linux/amd64 > "$REL/build.log" 2>&1; echo "exit=$?" > $REL/build.status

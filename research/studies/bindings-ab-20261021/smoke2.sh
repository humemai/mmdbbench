#!/usr/bin/env bash
# REMOVE WHEN: the bindings A/B study (README.md here) is finished.
# smoke2.sh [ROWS]: UNTIMED smoke of loadpath.py and vectors.py (every arm once, small sizes) on cores 12,13, nice 10, with the pr390 overlay or WHEEL. Prints the check line and the RESULT lines; the numbers are not timings.
H=$(cd "$(dirname "$0")" && pwd); N=${1:-20000}; export BENCH_HEAP=${BENCH_HEAP:-2g}; [ -z "${WHEEL:-}" ] && export OVERLAY=${OVERLAY:-$HOME/build-scratch/bindings-ab-overlay/pr390}
run() { echo "== $*"; nice -n 10 taskset -c 12,13 "$H/py.sh" "$@" 2>&1 | grep -a -E "^CHECK|^RESULT (total|build_s|rows_lost|rows_per_s|workers|cpus|recall|first|rebuild|load)|Error|Exception|assert|Traceback" | head -14; }

for a in mbr_default mbr_high mbr_high+rebuild int8; do run vectors.py --arm $a --rows 5000 --dim 32; done

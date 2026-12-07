#!/usr/bin/env bash
# run.sh LIBDIR JDK TAG [HOSTS] [RUNS]: TsFieldPredicate through the sweep's run1.sh (cores 6-7, 4g). Run only when the laptop is quiet.
S=$(cd "$(dirname "$0")" && pwd); R1=$S/../regression-sweep-fd407f1bc0-20261009/run1.sh; mkdir -p "$S/out"
XMX=3g MEM=4g TMO=1500 "$R1" "$S/TsFieldPredicate.java" "$1" "$2" "$S/out/$3" "${4:-1000}" "${5:-7}"
grep -E "^engine|RESULT|Exception|error" "$S/out/$3.txt" | cut -c1-260

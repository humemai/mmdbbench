#!/usr/bin/env bash
# hs2.sh LABEL ARGS...: one hstress2 run, one line of output
L=$1; shift
echo "$L: $(./run.sh SqlMeta.java ${LIB:-cecb} ${JDK:-25} hstress2 "$@" 2>&1 | tail -1 | cut -c1-200)"

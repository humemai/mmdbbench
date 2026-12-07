#!/usr/bin/env bash
# bisect-layout.sh SECTION FROM TO layout... : which layout makes the harness fail with a commit error
SEC=$1; FROM=$2; TO=$3; shift 3
for l in "$@"; do
  n=$(./run.sh SqlMeta.java cecb 25 run $FROM $TO threads=1 section=$SEC layouts=$l 2>&1 | grep -c HARNESS-ERROR)
  echo "layout=$l harness-errors=$n"
done

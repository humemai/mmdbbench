#!/usr/bin/env bash
# Export the mini's sysstat daily files (copied read-only from /var/log/sysstat on the mini, 10-minute samples) to
# CSV, one file per activity, UTC epoch timestamps (sadf -d -U). Usage: export_sar.sh <dir with saDD files> <out dir>
# The timestamp of a sample is the END of its interval (the 'interval' column is the length in seconds).
set -eu
SA=$1; OUT=$2
mkdir -p "$OUT"
export LC_ALL=C
for act in "cpu:-u -P ALL" "paging:-B" "mem:-r" "swap:-S" "queue:-q" "disk:-d" "swapio:-W" "io:-b"; do
  name=${act%%:*}; opts=${act#*:}
  : > "$OUT/$name.csv"
  for f in sa28 sa29 sa30 sa31 sa01 sa02 sa03; do
    # shellcheck disable=SC2086
    sadf -d -U "$SA/$f" -- $opts | grep -v '^#' >> "$OUT/$name.csv"
  done
done

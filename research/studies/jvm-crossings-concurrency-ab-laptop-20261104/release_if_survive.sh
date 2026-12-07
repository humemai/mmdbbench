#!/usr/bin/env bash
# REMOVE WHEN: the jvm-crossings-concurrency-ab-laptop-20261104 study is finished. The release MEASURE line's wrapper: runs release.sh only when the step-0 probe (../jvm-crossings-concurrency-probe-20261104/queue.out) printed `VERDICT survive` (README: the probe gates the study).
# Exit 3 otherwise, so the line fails visibly and skip/jvm-crossings-concurrency-ab-laptop-20261104@ab stays.
set -u
H=$(cd "$(dirname "$0")" && pwd); P=$H/../jvm-crossings-concurrency-probe-20261104/queue.out
if ! grep -q '^VERDICT survive' "$P" 2> /dev/null; then echo "release_if_survive: the probe did not survive: $(grep -m1 '^VERDICT' "$P" 2> /dev/null || echo "no VERDICT line in $P")"; exit 3; fi
exec bash "$H/release.sh"

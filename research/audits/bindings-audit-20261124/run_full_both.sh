#!/usr/bin/env bash
# the whole test directory, JVM wheel first, then native, nice 19, one after the other
set -u
D=$REPOS/humemai/mmdbbench/.notes/bench/bindings-audit-20261124
rm -f "$D/raw/full-done.flag"
for w in jvm native; do
    timeout 3300 bash "$D/run_tests_overlay_all.sh" "$w" tests >"$D/raw/full-$w.log" 2>&1
    echo "exit $?" >>"$D/raw/full-$w.log"
done
echo done >"$D/raw/full-done.flag"

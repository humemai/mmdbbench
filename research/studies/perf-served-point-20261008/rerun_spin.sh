#!/bin/bash
# dedicated-core re-run: 8 rounds (0 discarded), per round temp + throttle delta
for c in 0 1 2 3 4 5 6 7; do taskset -c $c nice -n 19 python3 -c "while True: pass" & done; sleep 1; SP=$(jobs -p); trap "kill $SP 2>/dev/null" EXIT
cd ~/build-scratch/perf-served-point
PKG=$(for t in /sys/class/thermal/thermal_zone*; do [ "$(cat $t/type)" = x86_pkg_temp ] && echo $t; done | head -1)
thr(){ cat /sys/devices/system/cpu/cpu*/thermal_throttle/core_throttle_count 2>/dev/null | paste -sd+ | bc; }
./start_server.sh arcadedb-c25:d36b4ca3a > out/start-rerun.txt 2>&1
taskset -c 4-7 ./uvpy.sh setup_data.py > out/setup-rerun.txt 2>&1
IP=$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' psp-arcadedb)
: > out/rerun-spin.txt
for rep in 0 1 2 3 4 5 6 7; do
  t0=$(thr); echo "ROUND $rep temp_start=$(cat $PKG/temp) load=$(cut -d' ' -f1 /proc/loadavg)" >> out/rerun-spin.txt
  for op in ping cy.noop cy.read1 sql.read1; do for r in lean raw rawjson; do
    echo "rep=$rep $(taskset -c 4-7 ./uvpy.sh py_probe.py $r $op 3000 2>&1 | tail -1)" >> out/rerun-spin.txt; done; done
  echo "rep=$rep $(PSP_HOST=$IP taskset -c 4-7 ./uvpy.sh py_probe.py raw cy.read1 3000 2480 | tail -1 | sed 's/raw      cy.read1/rawIP    cy.read1/')" >> out/rerun-spin.txt
  echo "rep=$rep $(python3 ~/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/protocol-audit3-20261007/harness/tcp_floor.py 4 0 5000 1 | tail -1 | sed 's/.*median/floor median/')" >> out/rerun-spin.txt
  echo "END $rep temp_end=$(cat $PKG/temp) throttle_delta=$(( $(thr) - t0 ))" >> out/rerun-spin.txt
done
docker rm -f -v psp-arcadedb >/dev/null
# embedded Java, server stopped, cores 0-3
: > out/rerun-spin-emb.txt
for rep in 0 1 2 3 4 5 6 7; do for op in cy.read1 cy.noop sql.read1; do
  echo "rep=$rep temp=$(cat $PKG/temp) $(taskset -c 0-3 java -Xms2g -Xmx2g -XX:+UseCompactObjectHeaders -Ddbpath=$PWD/embdb/db -cp 'lib-emb/*' PointJava.java emb $op 5000 2>&1 | grep '^embedded' | tail -1)" >> out/rerun-spin-emb.txt; done; done

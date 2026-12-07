#!/usr/bin/env bash
# REMOVE WHEN: see GavLightFuzz.java. hunt-race.sh's mix on #10432's head d576456843, 4 rounds, cores 12-13. out/...-racepr-<i>.txt
H=$(cd "$(dirname "$0")" && pwd); cd "$H"
for i in 1 2 3 4; do JX="-Dunidir=W -Dwshare=0.5 -Dtwins=0.4 -Dselfloops=0.3 -Dintx=1 -Dreport=1 -Dnomin=1" TAG=racepr-$i CPUS=12-13 ./run.sh d576456843 25 SYNCHRONOUS 151 650 25 1 > /dev/null 2>&1
  echo "$(date +%H:%M) round $i: $(grep -c 'RESULT FOUND' out/d576456843-25-SYNCHRONOUS-151-650-racepr-$i.txt) found"; done; echo RACEPR-DONE

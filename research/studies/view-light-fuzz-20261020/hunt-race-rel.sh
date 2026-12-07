#!/usr/bin/env bash
# REMOVE WHEN: see GavLightFuzz.java. hunt-race.sh's mix: 3 rounds on 26.10.2 (e5040d0339), then 4 more on #10432's head (rounds 5-8), cores 12-13.
H=$(cd "$(dirname "$0")" && pwd); cd "$H"; J="-Dunidir=W -Dwshare=0.5 -Dtwins=0.4 -Dselfloops=0.3 -Dintx=1 -Dreport=1 -Dnomin=1"
for i in 1 2 3; do JX="$J" TAG=racerel-$i CPUS=12-13 ./run.sh e5040d0339 25 SYNCHRONOUS 151 650 25 1 > /dev/null 2>&1; echo "$(date +%H:%M) 26.10.2 round $i: $(grep -c 'RESULT FOUND' out/e5040d0339-25-SYNCHRONOUS-151-650-racerel-$i.txt) found"; done
for i in 5 6 7 8; do JX="$J" TAG=racepr-$i CPUS=12-13 ./run.sh d576456843 25 SYNCHRONOUS 151 650 25 1 > /dev/null 2>&1; echo "$(date +%H:%M) d576456843 round $i: $(grep -c 'RESULT FOUND' out/d576456843-25-SYNCHRONOUS-151-650-racepr-$i.txt) found"; done
echo RACEREL-DONE

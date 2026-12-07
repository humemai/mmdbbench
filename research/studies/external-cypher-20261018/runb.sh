#!/bin/bash
# usage: run.sh <jdk 21|25> <build 26.10.2|main> <script.cyp>
H=$(cd "$(dirname "$0")"; pwd)
for c in $(docker ps -q); do case "$(docker inspect --format "{{.HostConfig.CpusetCpus}}" $c)" in *8*|*9*|*10*|*11*) case "$(docker inspect --format "{{.HostConfig.CpusetCpus}}" $c)" in 12-15) ;; *) echo busy; exit 1;; esac;; esac; done
av=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo); [ $((av-4)) -lt 8 ] && { echo lowmem; exit 1; }
if [ "$2" = main ]; then LIB=~/build-scratch/jars-a2c54ef20f/arcadedb-lib; else LIB=~/build-scratch/jars-e5040d0339/arcadedb-lib; fi
D=$(mktemp -d ~/build-scratch/ext-XXXX)
if [ "$1" = 25 ]; then IMG=eclipse-temurin:25-jdk; FL="-XX:+UseCompactObjectHeaders"; else IMG=eclipse-temurin:21-jdk; FL=""; fi
docker run --rm --cpuset-cpus 8-11 -m 4g --user "$(id -u):$(id -g)" -e HOME=/d -w /d -v "$D:/d" -v "$LIB:/alib:ro" -v "$HOME/build-scratch/hunt-proto/clientdeps/lib:/clib:ro" -v "$H:/src:ro" $IMG java -Xmx2g $FL --add-modules=jdk.incubator.vector -cp '/alib/*:/clib/*' /src/${PROG:-R}.java /d /src/$3 2>&1 | grep -v -E "^WARNING|INFO"
rm -rf "$D"

#!/bin/zsh
# usage: run.sh JARDIR JDK(25|21) TAG [filter] [seed]   (one container at a time, cores 12-15)
D=${0:A:h}; mkdir -p $D/out $D/work
docker run --rm --name scd-$3 --cpuset-cpus 12-15 -m 4g -v $1:/alib:ro -v $D:/w eclipse-temurin:$2-jdk \
  java -Xmx2g $([[ $2 == 25 ]] && echo -XX:+UseCompactObjectHeaders) -cp '/alib/*' /w/SchemaChange.java /w/work "${4:-}" "${5:-42}" 2>&1 \
  | grep -v '^WARNING\|^\[\|^\* \|^Execution without\|^The following cause\|^For more info\|^To disable\|^$\|^20[0-9][0-9]-' > $D/out/$3.txt

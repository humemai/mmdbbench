#!/bin/zsh
# usage: runmin.sh JARDIR JDK TAG
D=${0:A:h}; mkdir -p $D/out $D/work
docker run --rm --name scd-$3 --cpuset-cpus 12-15 -m 4g -v $1:/alib:ro -v $D:/w eclipse-temurin:$2-jdk \
  java -Xmx2g $([[ $2 == 25 ]] && echo -XX:+UseCompactObjectHeaders) -cp '/alib/*' /w/Min.java /w/work 2>&1 \
  | grep -v '^WARNING\|^\[\|^\* \|^Execution without\|^The following cause\|^For more info\|^To disable\|^$\|^20[0-9][0-9]-' > $D/out/$3.txt

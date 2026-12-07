#!/usr/bin/env bash
H=$HOME/build-scratch; A=$H/alloc-10582; rm -f $H/gremlin-10582.done; : > $A/gremlin.out
for i in ${ROUNDS:-1 2 3 4 5 6}; do for v in head base; do
  W=$H/wt-10582; [ $v = base ] && W=$H/wt-10582-base
  G=$(git -C $W rev-parse --path-format=absolute --git-common-dir)
  L=$A/gremlin-$v-$i.log
  [ $(date +%H%M) -ge 0130 ] && [ $(date +%H%M) -lt 0900 ] && { echo "STOP night" >> $A/gremlin.out; break 2; }
  docker run --rm -m 6g --user $(id -u):$(id -g) -e HOME=/tmp/h -e MAVEN_OPTS=-Duser.home=/tmp/h -v ~/.m2:/tmp/h/.m2 -v $W:$W -v $G:$G -w $W maven:3.9-eclipse-temurin-21 \
    ./mvnw -B -pl gremlin-it -am package -Dtest=Issue9749GremlinRuntimeProductionModeTest -Dsurefire.failIfNoSpecifiedTests=false -Dmaven.buildNumber.skip=true -DbuildNumber=local -Dmaven.javadoc.skip=true -DargLine="-Xmx2g" > $L 2>&1
  echo "$v $i exit=$? $(grep -E "Tests run:.*Issue9749" $L | tail -1)" >> $A/gremlin.out
done; done
date -Is > $H/gremlin-10582.done

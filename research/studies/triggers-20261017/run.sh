#!/usr/bin/env zsh
# usage: run.sh <jars-dir> <jdk-image> <tag>
D=$(cd "$(dirname "$0")" && pwd); mkdir -p $D/out $D/work
docker run --rm --name "trg-$3" --user "$(id -u):$(id -g)" --cpuset-cpus 12-15 -m 4g -v "$1":/alib:ro -v "$D":/src:ro -v "$D/work":/work "$2" \
  java -Xmx2g ${FLAGS-} -cp "/alib/*" /src/${CLS:-T}.java > "$D/out/$3.txt" 2>&1

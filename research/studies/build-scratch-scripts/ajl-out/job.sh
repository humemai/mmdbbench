#!/usr/bin/env bash
set -euo pipefail
O=$BUILD_SCRATCH/ajl-out
export PATH=$O/shim:$PATH
export CI=1
TAG=26.11.1-SNAPSHOT
rm -rf $O/jars && mkdir -p $O/jars
docker run --rm arcadedata/arcadedb:$TAG tar -cf - -C /home/arcadedb lib | tar -xf - -C $O/jars
echo "jars: $(ls $O/jars/lib | wc -l) from image $(docker image inspect arcadedata/arcadedb:$TAG --format '{{.Id}}')" | tee $O/jars.txt
for v in baseline after; do
  d=$BUILD_SCRATCH/arcadedb-python-baseline; [ $v = after ] && d=$BUILD_SCRATCH/arcadedb-python-jre-trim
  echo "=== build $v in $d $(date)"
  ( cd $d && ARCADEDB_TAG=$TAG ./scripts/build.sh linux/amd64 3.12 $O/jars/lib )
  rm -rf $O/$v && mkdir -p $O/$v && cp $d/dist/*.whl $O/$v/
  ls -l $O/$v
done
echo "JOBDONE $(date)"

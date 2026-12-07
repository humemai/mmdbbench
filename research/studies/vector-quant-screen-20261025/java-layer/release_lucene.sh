#!/usr/bin/env bash
# release_lucene.sh: remove the skip marker of a Lucene-study or build-study timed queue line once its cell's Lucene prep (lu-prep-CELL.OK) AND the matching dry run (lu-dry.OK for the lucene lines, lu-build-dry.OK for the
# build lines) ended OK. Called by prep_lucene_cell.sh and dry_lucene.sh. Pattern of release_int8.sh.
H=$(cd "$(dirname "$0")" && pwd); SK=$H/../../laptop-night-queue-20261022/skip
for spec in sift128-100000:sift128-100k dbpedia-openai3-1536-100000:dbpedia-100k dbpedia-openai3-768-100000:dbpedia-768-100k dbpedia-openai3-256-100000:dbpedia-256-100k; do
  cell=${spec%%:*}; id=${spec##*:}
  if [ -e "$H/lu-prep-$cell.OK" ] && [ -e "$H/lu-dry.OK" ]; then [ -e "$SK/vector-quant-screen-20261025_java-layer@lucene-$id" ] && rm -f "$SK/vector-quant-screen-20261025_java-layer@lucene-$id" && echo "$(date -Is) released queue line lucene-$id"; fi
  if [ -e "$H/lu-prep-$cell.OK" ] && [ -e "$H/lu-build-dry.OK" ]; then [ -e "$SK/vector-quant-screen-20261025_java-layer@build-$id" ] && rm -f "$SK/vector-quant-screen-20261025_java-layer@build-$id" && echo "$(date -Is) released queue line build-$id"; fi
done
exit 0

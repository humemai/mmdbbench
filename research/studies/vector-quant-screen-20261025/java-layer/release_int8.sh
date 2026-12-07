#!/usr/bin/env bash
# release_int8.sh: remove the skip marker of an INT8 timed queue line once BOTH its cell's untimed prep (int8-prep-CELL.OK) and the timed-script dry run (int8-dry.OK) ended OK. Called by prep_int8_cell.sh and dry_int8.sh.
H=$(cd "$(dirname "$0")" && pwd); SK=$H/../../laptop-night-queue-20261022/skip
for spec in sift128-100000:int8-sift128-100k dbpedia-openai3-1536-100000:int8-dbpedia-100k dbpedia-openai3-768-100000:int8-dbpedia-768-100k dbpedia-openai3-256-100000:int8-dbpedia-256-100k; do
  cell=${spec%%:*}; id=${spec##*:}
  if [ -e "$H/int8-prep-$cell.OK" ] && [ -e "$H/int8-dry.OK" ]; then rm -f "$SK/vector-quant-screen-20261025_java-layer@$id" && echo "$(date -Is) released queue line $id"; fi
done

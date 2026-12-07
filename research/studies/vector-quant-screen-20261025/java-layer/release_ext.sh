#!/usr/bin/env bash
# release_ext.sh: remove the skip marker of a reopen queue line once its cell's prep ran (ext-prep-reopen-CELL.OK, written by prep_ext_cell.sh) AND the dry run ended OK (ext-dry-reopen.OK, written by dry_ext.sh). Pattern of release_lucene.sh.
H=$(cd "$(dirname "$0")" && pwd); SK=$H/../../laptop-night-queue-20261022/skip
for spec in sift128-100000:sift128-100k dbpedia-openai3-1536-100000:dbpedia-100k dbpedia-openai3-768-100000:dbpedia-768-100k dbpedia-openai3-256-100000:dbpedia-256-100k; do
  cell=${spec%%:*}; id=${spec##*:}
  if [ -e "$H/ext-prep-reopen-$cell.OK" ] && [ -e "$H/ext-dry-reopen.OK" ]; then [ -e "$SK/vector-quant-screen-20261025_java-layer@reopen-$id" ] && rm -f "$SK/vector-quant-screen-20261025_java-layer@reopen-$id" && echo "$(date -Is) released queue line reopen-$id"; fi
done
exit 0

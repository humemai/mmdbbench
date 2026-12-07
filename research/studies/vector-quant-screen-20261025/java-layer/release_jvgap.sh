#!/usr/bin/env bash
# release_jvgap.sh: remove the skip marker of a jvgap timed queue line once its cell's untimed prep (jvgap-prep-<sha10>-<cell>.OK) AND the dry run of the timed script (jvgap-dry-<sha10>.OK) ended OK.
# Called by prep_jvgap_cell.sh and dry_jvgap.sh. Pattern of release_main.sh: only the two markers named below, never anything else.
H=$(cd "$(dirname "$0")" && pwd); SK=$H/../../laptop-night-queue-20261022/skip; S=614090f38f
for spec in sift128-100000:jvgap-sift128-100k dbpedia-openai3-1536-100000:jvgap-dbpedia-100k; do
  cell=${spec%%:*}; id=${spec##*:}
  if [ -e "$H/jvgap-prep-$S-$cell.OK" ] && [ -e "$H/jvgap-dry-$S.OK" ]; then [ -e "$SK/vector-quant-screen-20261025_java-layer@$id" ] && rm -f "$SK/vector-quant-screen-20261025_java-layer@$id" && echo "$(date -Is) released queue line $id"; fi
done
exit 0

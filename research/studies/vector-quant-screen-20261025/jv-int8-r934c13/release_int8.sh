#!/usr/bin/env bash
# release_int8.sh: remove the skip marker of a re-run timed queue line once ALL THREE exist (and dry.OK's Z-identity line names the current jar, Z's jar sha equal to A's): build-r934c13.OK (jar, layer, plumbing smoke), prep-CELL.OK (its cell's untimed prep) and dry.OK (the dry run with the jar identity proof).
# Called by prep_int8_cell.sh and dry_int8.sh (the later of the two releases). Copy of ../java-layer/release_int8.sh; the queue ids carry the -r934c13 suffix.
H=$(cd "$(dirname "$0")" && pwd); SK=$H/../../laptop-night-queue-20261022/skip
. "$H/env.sh"   # INT8_JAR: the build on disk
# the dry run must have proven the A/A arm: dry.OK carries the Z-identity line (Z, A and B ran on one jar) and its sha256 is the CURRENT jar's
ZOK=0; [ -n "${INT8_JAR:-}" ] && [ -f "$INT8_JAR" ] && [ -e "$H/dry.OK" ] && grep -q "^Z-identity ok jar $(sha256sum "$INT8_JAR" | cut -d' ' -f1)\$" "$H/dry.OK" && ZOK=1
for spec in sift128-100000:int8-sift128-100k-r934c13 dbpedia-openai3-1536-100000:int8-dbpedia-100k-r934c13 dbpedia-openai3-768-100000:int8-dbpedia-768-100k-r934c13 dbpedia-openai3-256-100000:int8-dbpedia-256-100k-r934c13; do
  cell=${spec%%:*}; id=${spec##*:}
  if [ "$ZOK" = 1 ] && [ -e "$H/build-r934c13.OK" ] && [ -e "$H/prep-$cell.OK" ] && [ -e "$H/dry.OK" ]; then rm -f "$SK/vector-quant-screen-20261025_jv-int8-r934c13@$id" && echo "$(date -Is) released queue line $id"; fi
done

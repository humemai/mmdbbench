#!/usr/bin/env bash
# release_ad.sh: remove the skip markers of the AD-variant queue lines (README "Re-pin 2026-10-29", re-pinned 2026-10-30). Called by dry_ad.sh and prep_ad_cell.sh; safe to call at any time, it only removes markers whose condition holds. Keyed by the sha10 S (L1AD, default a3a5d12457): files of another sha release nothing.
#   build-ad-<id>  (no prep, BuildBench builds its own databases): released when the dry run passed at S, i.e. ad-dry-S.OK exists (written by dry_ad.sh on success).
#   reopen-ad-<id> : released when ad-dry-S.OK AND ad-prep-S-CELL.OK both exist (the prep ended OK on these jars, and the dry run proved the engine jar and the plumbing).
# Pattern of release_ext.sh.
H=$(cd "$(dirname "$0")" && pwd); SK=$H/../../laptop-night-queue-20261022/skip; S=${L1AD:-a3a5d12457}; P=vector-quant-screen-20261025_java-layer
rel() { [ -e "$SK/$P@$1" ] && rm -f "$SK/$P@$1" && echo "$(date -Is) released queue line $1"; return 0; }
[ -e "$H/ad-dry-$S.OK" ] || { echo "release_ad: no ad-dry-$S.OK yet, nothing released"; exit 0; }
for spec in sift128-100000:sift128-100k dbpedia-openai3-1536-100000:dbpedia-100k dbpedia-openai3-768-100000:dbpedia-768-100k dbpedia-openai3-256-100000:dbpedia-256-100k; do
  cell=${spec%%:*}; id=${spec##*:}
  rel "build-ad-$id"
  [ -e "$H/ad-prep-$S-$cell.OK" ] && rel "reopen-ad-$id"
done
exit 0

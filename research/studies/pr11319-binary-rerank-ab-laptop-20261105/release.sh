#!/usr/bin/env bash
# release.sh: remove the skip marker of the pr11319 timed queue line once the untimed prep of the real cell (prep-dbpedia-openai3-1536-100000.OK) AND the dry run (dry.OK) ended ok. Called by dry.sh (and by hand after prep.sh
# if the dry run ended first). Removes only the one marker named below, never anything else. The marker is created by the study's author with `touch`; the queue line is added by the queue's owner.
H=$(cd "$(dirname "$0")" && pwd); SK=$H/../laptop-night-queue-20261022/skip/pr11319-binary-rerank-ab-laptop-20261105@ab
if [ -e "$H/prep-dbpedia-openai3-1536-100000.OK" ] && [ -e "$H/dry.OK" ]; then
  if [ -e "$SK" ]; then rm -f "$SK" && echo "$(date -Is) released queue line pr11319-binary-rerank-ab-laptop-20261105@ab"; else echo "release: no skip marker (already released)"; fi
else echo "release: prep marker or dry.OK missing; skip marker kept"; fi
exit 0

#!/usr/bin/env bash
# REMOVE WHEN: the fulltext-measure-20261107 study is reported or dropped. WRITTEN 2026-11-07, NOT RUN.
# fetch.sh: DOWNLOADS THE THREE BEIR DATASETS. THE USER MUST APPROVE THIS SCRIPT BEFORE IT RUNS (about 23 MB in total, public HTTPS, no credentials). Nothing else in the study downloads anything except the uv wheels of tantivy and psycopg.
#   scifact   https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/scifact.zip    2,816,079 bytes (HEAD request of 2026-11-07)   upstream md5 5f7d1de60b170fc8027bb7898e2efca1 (BEIR README table)
#   nfcorpus  https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/nfcorpus.zip   2,448,432 bytes                                 upstream md5 a89dba18a62ef92f7d323ec890a0d38d
#   fiqa      https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets/fiqa.zip       17,948,027 bytes                                upstream md5 17918ed23cd04fb15047f73e6c3bd9d9
# What it does, in order: download each zip into $DATA/zips (skipped when a pinned, matching zip exists), check the size and the upstream md5 (a mismatch stops; FTM_MD5_OVERRIDE=1 continues and records it), extract each zip into its OWN new directory and move
# the dataset folder into $DATA/<name> (zipfile extractall refuses paths that escape), then WRITE $DATASET_PINS ONCE: sha256 of the zip and of corpus.jsonl, queries.jsonl and qrels/test.tsv. If the pin file already holds hashes, it only VERIFIES them and exits
# nonzero on any difference (the datasets are pinned by the FIRST fetch; a later difference is a finding, never silently re-pinned).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
BASEURL=https://public.ukp.informatik.tu-darmstadt.de/thakur/BEIR/datasets
declare -A MD5=( [scifact]=5f7d1de60b170fc8027bb7898e2efca1 [nfcorpus]=a89dba18a62ef92f7d323ec890a0d38d [fiqa]=17918ed23cd04fb15047f73e6c3bd9d9 )
declare -A SIZE=( [scifact]=2816079 [nfcorpus]=2448432 [fiqa]=17948027 )
fail() { echo "fetch.sh: $*" >&2; exit 1; }
sha() { sha256sum "$1" | cut -d' ' -f1; }
mkdir -p "$DATA/zips"
PINNED=0; grep -q 'TO BE PINNED' "$DATASET_PINS" 2> /dev/null || { [ -s "$DATASET_PINS" ] && PINNED=1; }
for ds in $DSETS; do
  z=$DATA/zips/$ds.zip
  if [ ! -s "$z" ]; then curl -fL --retry 3 --max-time 900 -o "$z.part" "$BASEURL/$ds.zip" && mv "$z.part" "$z" || fail "download of $ds failed"; fi
  [ "$(stat -c %s "$z")" = "${SIZE[$ds]}" ] || fail "$ds.zip is $(stat -c %s "$z") bytes, expected ${SIZE[$ds]} (the size differs from the HEAD request of 2026-11-07)"
  m=$(md5sum "$z" | cut -d' ' -f1)
  if [ "$m" != "${MD5[$ds]}" ]; then
    echo "fetch.sh: $ds.zip md5 $m differs from the upstream table ${MD5[$ds]}" >&2
    [ "${FTM_MD5_OVERRIDE:-0}" = 1 ] || fail "stopping; inspect the file, then rerun with FTM_MD5_OVERRIDE=1 if the upstream table is the one that is stale"
  fi
  if [ ! -s "$DATA/$ds/corpus.jsonl" ]; then
    x=$DATA/zips/$ds.x; rm -rf "$x"; mkdir -p "$x"
    uv run --no-project python -I -c 'import sys,zipfile; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])' "$z" "$x" || fail "extract of $ds failed"
    [ -s "$x/$ds/corpus.jsonl" ] && [ -s "$x/$ds/queries.jsonl" ] && [ -s "$x/$ds/qrels/test.tsv" ] || fail "$ds.zip does not have the expected layout (corpus.jsonl, queries.jsonl, qrels/test.tsv)"
    rm -rf "$DATA/$ds" && mv "$x/$ds" "$DATA/$ds" && rmdir "$x"
  fi
done
NEW=$(mktemp "$DATA/pins.XXXXXX")
{ echo "# DATASET_PINS written by fetch.sh on $(date -Is): sha256 of the zip and of the three files each study stage reads. Written once; later runs only verify."
  for ds in $DSETS; do
    echo "sha256 $(sha "$DATA/zips/$ds.zip") zips/$ds.zip"
    for f in corpus.jsonl queries.jsonl qrels/test.tsv; do echo "sha256 $(sha "$DATA/$ds/$f") $ds/$f"; done
  done; } > "$NEW"
if [ "$PINNED" = 1 ]; then
  bad=0
  while read -r tag hash file; do [ "$tag" = sha256 ] || continue; [ "$(sha "$DATA/$file")" = "$hash" ] || { echo "fetch.sh: PIN MISMATCH $file" >&2; bad=1; }; done < "$DATASET_PINS"
  rm -f "$NEW"; [ $bad = 0 ] && { mkdir -p "$BASE/markers" && : > "$BASE/markers/fetch.OK"; echo "fetch.sh: all datasets match DATASET_PINS"; exit 0; } || exit 1
fi
mv "$NEW" "$DATASET_PINS" && mkdir -p "$BASE/markers" && : > "$BASE/markers/fetch.OK" && echo "fetch.sh: wrote $DATASET_PINS (first fetch pins the datasets)"

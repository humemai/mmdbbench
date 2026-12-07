#!/usr/bin/env bash
# run.sh JARS_DIR [NQ] [DATA_DIR]: BoundedPageReads v2 (README.md), quantization NONE INT8 BINARY x page cache 16 64 256 MiB x search cache default|off x path api-search api-read sql-rid.
# Real data: DATA_DIR (default vector-quant-screen/data/dbpedia-openai3-768-100000: base.npy 100000 x 768, q.npy 1000, gt.npy exact top-10 over all 100000 rows, COSINE), mounted read-only at /data.
# One fresh JVM per cell, JDK 25 (docker eclipse-temurin:25-jdk, javac inside, jars read-only, cores $CPUS default 4,5, 7 GB, -Xmx5g). Untimed: counts only.
# Databases and the log go to $OUT (default ~/build-scratch/page-reads-bounded-73-20261030, disk, never /tmp); databases are removed at the end.
# Output: stdout. RESULT lines are printed by the probe with a leading newline and matched ANYWHERE on a log line (engine log lines carry no trailing newline).
# Exit nonzero if any step fails, a counter is missing, the cell count is not 54, a stamp is missing, or NONE recall@10 on api-search is below 0.90 at any cache size (RECALL-LOW).
set -u
J=$1; NQ=${2:-800}; D=${3:-$HOME/build-scratch/vector-quant-screen/data/dbpedia-openai3-768-100000}; CPUS=${CPUS:-4,5}; H=$(cd "$(dirname "$0")" && pwd)
OUT=${OUT:-$HOME/build-scratch/page-reads-bounded-73-20261030}
mkdir -p "$OUT" && rm -rf "$OUT"/db-* "$OUT/truth.txt" "$OUT/results.txt" || exit 2
[ -d "$J" ] || { echo "NO-JARS $J"; exit 2; }
for f in base.npy q.npy gt.npy meta.json; do [ -s "$D/$f" ] || { echo "NO-DATA $D/$f"; exit 2; }; done
echo "STAMP jars $J"; cat "$J/../BUILD-INFO.txt" 2>/dev/null | head -2 | sed 's/^/STAMP buildinfo /'
echo "STAMP date $(date -Is) cpus $CPUS nq $NQ out $OUT"
echo "STAMP data $D"; (cd "$D" && sha256sum base.npy q.npy gt.npy meta.json | sed 's/^/STAMP data sha256 /'); cut -c1-300 "$D/meta.json" | sed 's/^/STAMP data meta /'
docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus "$CPUS" -m 7g -v "$J:/jars:ro" -v "$H:/w:ro" -v "$D:/data:ro" -v "$OUT:/out" -w /out eclipse-temurin:25-jdk bash -c "
  mkdir -p /out/classes && javac -cp '/jars/*' -d /out/classes /w/BoundedPageReads.java || exit 90
  fail=0
  for qt in NONE INT8 BINARY; do
    java -Xmx5g -XX:+UseCompactObjectHeaders -cp '/jars/*:/out/classes' BoundedPageReads prep /out/db-\$qt /data \$qt || { echo; echo \"PREP-FAIL \$qt\"; fail=1; }
  done
  for qt in NONE INT8 BINARY; do
    [ -d /out/db-\$qt ] || continue
    for sc in default off; do
      for c in 16 64 256; do
        for p in api-search api-read sql-rid; do
          echo; echo \"== \$qt cache \$c search_cache \$sc \$p\"
          java -Xmx5g -XX:+UseCompactObjectHeaders -cp '/jars/*:/out/classes' BoundedPageReads query /out/db-\$qt \$qt \$p \$c \$sc $NQ /data || { echo; echo \"STEP-FAIL \$qt \$c \$sc \$p\"; fail=1; }
        done
      done
    done
  done
  exit \$fail" > "$OUT/run.log" 2>&1; rc=$?
# every probe line, wherever it sits on a log line
grep -oE '(RESULT .*|== (NONE|INT8|BINARY) cache .*|STEP-FAIL .*|PREP-FAIL .*)' "$OUT/run.log" | cut -c1-600 > "$OUT/results.txt"
cat "$OUT/results.txt"
ncell=$(grep -c '^RESULT arm=' "$OUT/results.txt")
crc=0
[ "$ncell" -eq 54 ] || { echo "CELLS-MISSING got $ncell expected 54"; crc=3; }
nstamp=$(grep -c '^RESULT stamp engine' "$OUT/results.txt")
[ "$nstamp" -eq 54 ] || { echo "STAMP-MISSING got $nstamp expected 54"; crc=3; }
# a RESULT line must carry every field; an empty value means a counter was not read
if grep '^RESULT arm=' "$OUT/results.txt" | grep -Evq 'reads_per_query=[0-9.]+ hits_per_query=[0-9.]+ recall10=[0-9.]+'; then echo "FIELD-MISSING"; crc=3; fi
# recall guard: NONE api-search is the exact-ish reference; below 0.90 at any cache size or search cache setting means a data or truth bug, not a result
nrec=$(grep -c '^RESULT arm=NONE .*path=api-search ' "$OUT/results.txt")
[ "$nrec" -eq 6 ] || { echo "RECALL-LOW guard saw $nrec NONE api-search lines, expected 6"; crc=3; }
grep '^RESULT arm=NONE .*path=api-search ' "$OUT/results.txt" | sed -E 's/.*cache_mib=([0-9]+).*recall10=([0-9.]+).*search_cache=([a-z]+).*/\1 \2 \3/' | while read -r cm rc10 scs; do
  awk -v r="$rc10" 'BEGIN{exit !(r+0 < 0.90)}' && echo "RECALL-LOW NONE api-search cache_mib=$cm search_cache=$scs recall10=$rc10"
done > "$OUT/recall-guard.txt"
if [ -s "$OUT/recall-guard.txt" ]; then cat "$OUT/recall-guard.txt"; crc=3; fi
[ "$rc" -eq 0 ] && [ "$crc" -eq 0 ] && rm -rf "$OUT"/db-* "$OUT/classes"
[ "$rc" -eq 0 ] && [ "$crc" -eq 0 ]; exit $?

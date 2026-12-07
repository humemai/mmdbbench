#!/usr/bin/env bash
# run.sh JARS_DIR [N] [DIM] [NQ]: SchemaPattern73 for QUANT in NONE INT8 x schema inline|split x modes (README.md), one fresh JVM per step, JDK 25
# (docker, cores $CPUS default 14,15, 4 GB, -Xmx3g). Untimed. Log: run.log, ids/. Exit nonzero if any step fails, a row is wrong, or the id files differ.
set -u
J=$1; N=${2:-50000}; DIM=${3:-768}; NQ=${4:-2000}; CPUS=${CPUS:-14,15}; H=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$H/ids" && rm -f "$H"/ids/*.txt
docker run --rm --user "$(id -u):$(id -g)" --cpuset-cpus "$CPUS" -m 4g -v "$J:/jars:ro" -v "$H:/w" -w /w eclipse-temurin:25-jdk bash -c "
  mkdir -p /tmp/c && javac -cp '/jars/*' -d /tmp/c SchemaPattern73.java || exit 90
  fail=0
  for qt in NONE INT8; do
    for sc in inline split; do
      java -Xmx3g -cp '/jars/*:/tmp/c' SchemaPattern73 build /tmp/db-\$sc-\$qt $N $DIM \$qt \$sc || { echo \"BUILD-FAIL \$qt \$sc\"; fail=1; continue; }
      if [ \$sc = inline ]; then modes='api-search api-fetch sql-rid sql-id sql-fields'; else modes='api-search api-fwd api-rev sql-rid sql-fwd sql-rev'; fi
      for m in \$modes; do
        echo \"== \$qt \$sc \$m\"
        java -Xmx3g -cp '/jars/*:/tmp/c' SchemaPattern73 query /tmp/db-\$sc-\$qt \$sc \$m $NQ $DIM /w/ids/\$sc-\$qt-\$m.txt || { echo \"STEP-FAIL \$qt \$sc \$m\"; fail=1; }
      done
      rm -rf /tmp/db-\$sc-\$qt
    done
  done
  exit \$fail" > "$H/run.log" 2>&1; rc=$?
grep -E '^(==|RESULT|PLAN|BUILD-FAIL|STEP-FAIL)' "$H/run.log" | cut -c1-400
# rows: per quantization every id file (5 inline + 6 split modes) must equal inline-api-search's: the same sorted top-10 entity ids per query
OVL='{delete s; n=split($1,a," "); split($2,b," "); for(i=1;i<=n;i++) s[a[i]]=1; c=0; for(i in b) if(b[i] in s) c++; t+=c; q++} END{printf "%.4f", t/(q*10)}'
crc=0
for qt in NONE INT8; do
  ref="$H/ids/inline-$qt-api-search.txt"
  [ -s "$ref" ] || { echo "ROWS-MISSING $ref"; crc=3; continue; }
  nf=0
  for f in "$H"/ids/*-"$qt"-*.txt; do
    [ -e "$f" ] || continue; nf=$((nf+1))
    if cmp -s "$ref" "$f"; then echo "ROWS-OK $(basename "$f")"; else
      echo "ROWS-DIFF $(basename "$f") overlap@10 $(paste -d'|' "$ref" "$f" | awk -F'|' "$OVL")"; crc=3; fi
  done
  [ "$nf" -eq 11 ] || { echo "ROWS-COUNT $qt files $nf expected 11"; crc=3; }
done
if [ -s "$H/ids/inline-NONE-api-search.txt" ] && [ -s "$H/ids/inline-INT8-api-search.txt" ]; then
  echo "INFO NONE vs INT8 (inline api-search) overlap@10 $(paste -d'|' "$H/ids/inline-NONE-api-search.txt" "$H/ids/inline-INT8-api-search.txt" | awk -F'|' "$OVL")"
fi
[ "$rc" -eq 0 ] && [ "$crc" -eq 0 ]; exit $?

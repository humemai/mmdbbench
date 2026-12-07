#!/usr/bin/env bash
# summarize.sh OUTDIR: one line per test class per phase: phase class tests failures errors skipped (from surefire TEST-*.xml).
set -u
OUT=${1:?out dir}
attr() { grep -m1 -o "<testsuite [^>]*>" "$1" | grep -o " $2=\"[^\"]*\"" | head -1 | sed -e 's/.*="//' -e 's/"$//'; }
n=0
for ph in compactor mergecheck full; do
  [ -d "$OUT/$ph" ] || continue
  rc=$(cat "$OUT/$ph.rc" 2>/dev/null || echo ?); sec=$(cat "$OUT/$ph.seconds" 2>/dev/null || echo ?)
  echo "PHASE $ph mvn_rc=$rc seconds=$sec"
  for x in "$OUT/$ph"/TEST-*.xml; do
    [ -e "$x" ] || { echo "  (no TEST-*.xml)"; break; }
    cls=$(attr "$x" name)
    echo "  $ph $cls tests=$(attr "$x" tests) failures=$(attr "$x" failures) errors=$(attr "$x" errors) skipped=$(attr "$x" skipped)"
    n=$((n+1))
  done
  # totals
  t=0; f=0; e=0; s=0
  for x in "$OUT/$ph"/TEST-*.xml; do [ -e "$x" ] || continue
    t=$((t+$(attr "$x" tests))); f=$((f+$(attr "$x" failures))); e=$((e+$(attr "$x" errors))); s=$((s+$(attr "$x" skipped))); done
  echo "TOTAL $ph classes=$(ls "$OUT/$ph"/TEST-*.xml 2>/dev/null | wc -l) tests=$t failures=$f errors=$e skipped=$s"
done
[ -f "$OUT/mergecheck.result" ] && { echo "--- MergeCheck"; cat "$OUT/mergecheck.result"; }
exit 0

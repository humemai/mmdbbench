#!/usr/bin/env bash
# REMOVE WHEN: the broad-case question of #10921 is answered (README). Copied 2026-10-30 from lookup-bisect-20261024/verdict.sh; the gating figure is HEADKEY in env.sh.
# verdict.sh OUT: the gating figure (SQL warm_ms) from OUT/ab-verdicts.log (ab.py --noise output).
# v2 (2026-10-24): gating figure = SQL warm_ms of LookupProbe (HEADKEY in env.sh); a step whose CI is wider than $MAXCI (hi - lo, env.sh: 0.15) is WEAK.
# Prints `<VERDICT> <ratio> [<lo>, <hi>] pairs=<n>` and exits 0 PRESENT (CI lower bound > 1.0 and median >= 1.10), 10 FLAT (CI contains 1 or median < 1.05), 11 WEAK (anything else, < 10 clean pairs, or a COLLISION / VERDICT: WEAK line in that section), 12 no data.
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"; O=${1:?out dir}; V=$O/ab-verdicts.log
[ -s "$V" ] || { echo "NODATA - [-, -] pairs=0"; exit 12; }
sec=$(awk -v k="$HEADKEY" '/^== /{p=(index($0,k)>0)} p' "$V")
[ -n "$sec" ] || { echo "NODATA - [-, -] pairs=0"; exit 12; }
clean=$(printf '%s\n' "$sec" | awk '/clean pairs/{c=$3; gsub(",","",c)} END{print c+0}')
col=$(printf '%s\n' "$sec" | grep -c -E '^COLLISION: [0-9]+ round|VERDICT: WEAK')
read -r ratio lo hi < <(printf '%s\n' "$sec" | awk '/median ratio/{lo=$9; hi=$10; gsub(/[\[\],]/,"",lo); gsub(/[\[\],]/,"",hi); print $6, lo, hi}')
[ -n "${ratio:-}" ] || { echo "WEAK - [-, -] pairs=$clean"; exit 11; }
name=WEAK; cls=11
if [ "$clean" -ge 10 ] && [ "$col" = 0 ]; then
  awk -v l="$lo" -v r="$ratio" 'BEGIN{exit !(l>1.0 && r>=1.10)}' && { name=PRESENT; cls=0; }
  awk -v l="$lo" -v h="$hi" -v r="$ratio" 'BEGIN{exit !((l<=1.0 && h>=1.0) || r<1.05)}' && { name=FLAT; cls=10; }
fi
awk -v l="$lo" -v h="$hi" -v w="$MAXCI" 'BEGIN{exit !(h-l>w)}' && { name=WEAK; cls=11; }
echo "$name $ratio [$lo, $hi] pairs=$clean"; exit $cls

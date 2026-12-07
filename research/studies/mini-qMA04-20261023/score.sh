#!/usr/bin/env bash
# score.sh: rescore every sw-* set in out/sweep on the laptop exactly as mini's ab_analyse.sh did (ab_jsonl.py + tools/ab.py --noise scratch/mini_noise.jsonl). Light, nice 19, no JVM.
B=$(cd "$(dirname "$0")/../.." && pwd); R=$(cd "$(dirname "$0")" && pwd); H=$B/nightly/harness; NZ=$R/scratch/mini_noise.jsonl
for d in $R/out/sweep/sw-*; do n=$(basename $d); rm -rf $d/jsonl
  AB_COLS=$([ $n = sw-cypherpointlookupparams-jdk25 ] && echo 1) ; [ -n "$AB_COLS" ] && export AB_COLS || unset AB_COLS
  nice -n 19 python3 -I $H/ab_jsonl.py $d >/dev/null; : > $R/verdicts/$n.log
  while IFS=$'\t' read -r i key; do echo "== $key" >> $R/verdicts/$n.log; nice -n 19 python3 $B/tools/ab.py $d/jsonl/$i.jsonl --noise $NZ >> $R/verdicts/$n.log 2>&1; done < $d/jsonl/keys.txt
done

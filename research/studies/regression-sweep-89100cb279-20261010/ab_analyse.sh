#!/usr/bin/env bash
# ab_analyse.sh NAME...: ab_jsonl.py + tools/ab.py --noise for each ab/NAME dir; writes ab/NAME/ab-verdicts.log and prints the verdict counts.
S=$(cd "$(dirname "$0")" && pwd); NZ=$HOME/build-scratch/laptop_noise.jsonl
for d in "$@"; do rm -rf "$S/ab/$d/jsonl"; python3 "$S/ab_jsonl.py" "$S/ab/$d" >/dev/null; : > "$S/ab/$d/ab-verdicts.log"
  while IFS=$'\t' read -r i key; do echo "== $key" >> "$S/ab/$d/ab-verdicts.log"; python3 "$S/../../tools/ab.py" "$S/ab/$d/jsonl/$i.jsonl" --noise "$NZ" >> "$S/ab/$d/ab-verdicts.log" 2>&1; done < "$S/ab/$d/jsonl/keys.txt"
  echo "### $d: $(grep -c '^==' "$S/ab/$d/ab-verdicts.log") figures; $(grep -h -o 'VERDICT.*' "$S/ab/$d/ab-verdicts.log" | sort | uniq -c | tr -s ' ' | tr '\n' ';')"
done

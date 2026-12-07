#!/usr/bin/env bash
# REMOVE WHEN: the campaign ends. night_score.sh [ID ...]: where each queued study stands and whether its answer may be reported. No ID = every line of queue.txt.
# Per study: state (DONE rc / skip / paused-or-waiting), rounds on disk, the fewest clean pairs over its figures (from <out>/ab.txt, written by the study after every round batch), and the verdict lines.
# Rule (laptop timing claims, campaign): only a study whose every figure has >= 10 clean pairs and NO collision (COLLISION: line in ab.txt) is reported; WEAK or not DONE -> add a rerun line (`<folder> OUT=ab2`) to queue.txt, never report it.
Q=$(cd "$(dirname "$0")" && pwd); R=$(dirname "$Q"); ids=("$@")
[ $# = 0 ] && while read -r f rest; do case "$f" in ''|'#'*) continue;; esac; o=; for kv in $rest; do case $kv in OUT=*) o=${kv#OUT=};; esac; done; ids+=("${o:+$f@$o}"); [ -z "$o" ] && ids[-1]=$f; done < "$Q/queue.txt"
for id in "${ids[@]}"; do
  f=${id%@*}; o=ab; [ "$f" != "$id" ] && o=${id#*@}; d=$R/$f/$o
  st="waiting/paused"; [ -e "$Q/skip/${id//\//_}" ] && st=skipped; [ -s "$Q/state/${id//\//_}.DONE" ] && st="DONE: $(cat "$Q/state/${id//\//_}.DONE")"
  rounds=$(ls "$d"/[AB]*.*.meta 2>/dev/null | sed 's#.*/[A-Z0-9]*\.\([0-9]*\)\.meta#\1#' | sort -un | wc -l)
  mc=$(awk '/^==/{n++} /^clean pairs/{gsub(",","",$3); if (m=="" || $3+0<m) m=$3+0} END{print (n? (m==""?"?":m) : "none")}' "$d/ab.txt" 2>/dev/null)
  mc=${mc:-none}; echo "== $id: $st; $rounds round(s) on disk; fewest clean pairs over the figures: $mc"
  case $st in DONE:\ rc=0*) done_ok=1;; *) done_ok=0;; esac
  # 2026-10-23: ANY collision (another timed job on cores 6-7: ab.py prints `COLLISION: k round(s) ...` and makes the VERDICT lines `VERDICT: WEAK`) makes the study not reportable, whatever its clean-pair count.
  col=$(grep -c '^COLLISION:' "$d/ab.txt" 2>/dev/null); col=${col:-0}
  if [ "$col" -gt 0 ]; then echo "   COLLISION in $col figure(s): another timed job overlapped this study (tools/ab.py, laptop_noise.py timed_trees); NOT reportable, rerun it alone (\`$f OUT=ab2\` in queue.txt)"
  # 2026-11-13: a study with its own scorer (ab-score.md, e.g. result-transport) can end WEAK on an interval width while every figure has >= 10 clean pairs; REPORTABLE above counted pairs only (ab3 of result-transport-ab-laptop-20261026 printed REPORTABLE and was WEAK 20).
  elif grep -q '^\*\*Result: WEAK' "$d/ab-score.md" 2>/dev/null; then echo "   NOT reportable as a whole: $d/ab-score.md ends WEAK (the study's own rule): report only the figures that pass its rule, never a WEAK figure; rerun the weak paths as a new OUT"
  elif [ "$done_ok" = 1 ] && [ "$mc" != none ] && [ "$mc" != "?" ] && [ "$mc" -ge 10 ]; then echo "   REPORTABLE (every figure >= 10 clean pairs); numbers: $d/ab.txt (ab.py --noise, ABBA, round 0 dropped)"; else echo "   not reportable (unfinished, or weak at the round cap): do not report; if it is DONE and weak, add \`$f OUT=ab2\` to queue.txt to rerun"; fi
  grep -hE "^==|VERDICT|median ratio|^COLLISION:|^OTHER-BENCH:" "$d/ab.txt" 2>/dev/null | cut -c1-170 | head -${SCORE_LINES:-60}
done

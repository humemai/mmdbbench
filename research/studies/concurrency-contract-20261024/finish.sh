#!/usr/bin/env bash
# finish.sh: wait (one shell loop, no LLM polling) until the five queued jobs ended, then regenerate README.md + concurrency.draft.md and commit (explicit paths, never pushed).
R=$(dirname "$(readlink -f "$0")"); cd "$R" || exit 1
want="results/jvm/jobA.out results/native/jobA.out results/jvm/jobB.out results/native/jobB.out results/native-ft/jobC.out"
for i in $(seq 1 1440); do
  n=0; for f in $want; do grep -q "^DONE\|3 runs without a result line" "$f" 2>/dev/null && n=$((n + 1)); done
  [ "$n" = 5 ] && break; sleep 30
done
echo "finish.sh: $n of 5 jobs ended"
python3 make_readme.py
git add -f -- README.md concurrency.draft.md results make_readme.py concurrency.tmpl.md
git commit -q -m "Concurrency-contract probes: results, generated README and docs draft ($n of 5 jobs ended)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- README.md concurrency.draft.md results make_readme.py concurrency.tmpl.md
echo "finish.sh: committed"; git log --oneline | head -1

#!/usr/bin/env bash
# Waits for the job (ALLDONE in run.out), then regenerates table.md + issue-draft.md and commits with explicit paths. Started detached by the agent.
cd "$(dirname "$0")"
until grep -q -E "ALLDONE|quiet_build: cancelled" run.out; do sleep 60; done
python3 make_draft.py || exit 1
cd ../../..   # .notes is its own git repo
D=bench/repros/vector-default-recall-20261024
F=""; for f in README.md repro.py run.py job.sh finish.sh table.py make_draft.py table.md issue-draft.md results.jsonl; do F="$F $D/$f"; done
git add $F
git commit -q -m "Repro: LSM_VECTOR default recall by scale, measured results and issue draft (not posted)" -m "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" -- $F

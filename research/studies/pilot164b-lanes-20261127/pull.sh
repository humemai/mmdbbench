#!/usr/bin/env bash
# pull.sh <new folder>: copies the claim folders of the pilot from the mini into <new folder>, read only on the mini, for judge.py.
# Order of a run (nothing here was run on the mini):
#   1. bash build.sh ~/build-scratch/pilot164b-run        then copy the built folder to mini:humem-drill/repros/ (only while no timed job runs)
#   2. on the mini, in the study folder: bash preflight.sh
#   3. queue_add_many with the Q0 rows of claims.tsv; then: bash pull.sh <dir> && judge.py smoke <dir>          (exit 0 only)
#   4. queue_add_many with the Q1 rows, then the Q2 rows (the `after` column is the `after` argument of each claim)
#   5. after round 2:  judge.py heat <dir>   (exit 3: hold the waiting claims and stop)
#   6. after round 6:  judge.py need-topup <dir>; if it names targets: plan.py topup 1 <targets> --out <new empty dir>, copy order-t1.json into the study
#      folder on the mini and into <dir>, queue the printed claims; once more with 2 if need-topup still names targets
#   7. judge.py report <dir>, once; read every lane-evidence.json line it prints before posting
# A claim that fails (exit 4: the lanes did not meet) holds the claims that wait for it: queue its stage again with -r2 on each out, and release the held claims only
# after that stage has ended.
# judge.py is run as: uv run --no-project --python 3.12 python -I -B <dir>/judge.py <command> <dir>
set -euo pipefail
D="${1:?usage: pull.sh <new folder>}"
test ! -e "$D"
mkdir -p "$D"
export SSH_AUTH_SOCK=/run/user/1000/gcr/.ssh
ssh -o BatchMode=yes mini "nice -n 19 taskset -c 18,19 bash -c 'cd humem-drill/repros/pilot164b-lanes-20261127 && shopt -s nullglob && tar -cf - order*.json targets.json judge.py SHA256SUMS */rows.jsonl */lane-evidence.json */analysis.txt */logs'" | tar -C "$D" -xf -
(cd "$D" && grep -E '  \./(order[^/]*\.json|targets\.json|judge\.py)$' SHA256SUMS | sha256sum --quiet -c -) && echo "pulled into $D; the study files match SHA256SUMS"

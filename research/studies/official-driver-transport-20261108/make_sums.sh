#!/usr/bin/env bash
# REMOVE WHEN: the study (README.md here) is reported or dropped. make_sums.sh: the generator of SHA256SUMS (every file of the study except logs, outputs and SHA256SUMS itself, plus both wheels).
# Run it after any edit of a pinned file, BEFORE queuing; run_ab_t.sh refuses to start when a listed file changed (DECISIONS #240 point 1, memory edit-a-pinned-study-file-refresh-sha256sums).
# README.md is pinned on purpose: the pre-registered rule cannot change after the dry run without the launcher stopping.
set -eu
H=$(cd "$(dirname "$0")" && pwd); cd "$H"
find . -type f \( -name '*.sh' -o -name '*.py' -o -name 'README.md' -o -name 'QUEUE-LINES.txt' -o -name 'estimate.out' -o -name '*.whl' -o -path './inputs/*' \) ! -path './logs/*' ! -path './ab-*' ! -path './dry*' ! -name '*.pyc' ! -path '*/__pycache__/*' | LC_ALL=C sort | xargs sha256sum > SHA256SUMS.new
mv SHA256SUMS.new SHA256SUMS; echo "SHA256SUMS: $(wc -l < SHA256SUMS) files"

#!/usr/bin/env bash
# REMOVE WHEN: the study (README.md here) is reported or dropped. make_sums.sh: the generator of SHA256SUMS (every file of the study except logs, outputs and SHA256SUMS itself).
# Run it after any edit of a pinned file, BEFORE queuing; run_ab.sh refuses to start when a listed file changed (DECISIONS #240 point 1, memory edit-a-pinned-study-file-refresh-sha256sums).
set -eu
H=$(cd "$(dirname "$0")" && pwd); cd "$H"
find . -type f \( -name '*.sh' -o -name '*.py' -o -name 'PINS' -o -name 'README.md' -o -name 'QUEUE-LINES.txt' -o -path './inputs/*' \) ! -path './logs/*' ! -path './ab-*' ! -path './dry*' ! -name '*.pyc' ! -path '*/__pycache__/*' | LC_ALL=C sort | xargs sha256sum > SHA256SUMS.new
mv SHA256SUMS.new SHA256SUMS; echo "SHA256SUMS: $(wc -l < SHA256SUMS) files"

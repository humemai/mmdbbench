#!/usr/bin/env bash
# REMOVE WHEN: the find-nearest-load-k-ab-laptop study is finished. pin_sums.sh: regenerates SHA256SUMS (program files, env.sh with its pins, data.sha256 when present). Called by wheels.sh and dry.sh after they write a pin. README.md is not pinned (dry_report.py fills it).
H=$(cd "$(dirname "$0")" && pwd); cd "$H" || exit 1
files="env.sh fnk.py check.py prep.sh run_ab.sh run_one.sh score.py dry.sh dry_report.py wheels.sh pin_sums.sh"; [ -s data.sha256 ] && files="$files data.sha256"
sha256sum $files > SHA256SUMS && echo "SHA256SUMS: $(wc -l < SHA256SUMS) files"

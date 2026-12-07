#!/usr/bin/env bash
# REMOVE WHEN: the vecparam-107-ab-laptop study is finished. pin_sums.sh: regenerates SHA256SUMS (program files, env.sh with its wheel pins, the four uv.lock files, data.sha256 and db.pins when present). README.md is not pinned.
H=$(cd "$(dirname "$0")" && pwd); cd "$H" || exit 1
files="env.sh overlay_jvm_head.sh vp.py build_db.py build_dbs.sh prep.sh run_ab.sh run_one.sh score.py dry.sh dry_report.py pin_sums.sh projects/jvm-base/uv.lock projects/jvm-head/uv.lock projects/native-base/uv.lock projects/native-head/uv.lock projects/jvm-base/pyproject.toml projects/jvm-head/pyproject.toml projects/native-base/pyproject.toml projects/native-head/pyproject.toml"
for f in data.sha256 db.pins; do [ -s $f ] && files="$files $f"; done
sha256sum $files > SHA256SUMS && echo "SHA256SUMS: $(wc -l < SHA256SUMS) files"

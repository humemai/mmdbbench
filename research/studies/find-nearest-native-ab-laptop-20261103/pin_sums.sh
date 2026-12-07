#!/usr/bin/env bash
# REMOVE WHEN: the find-nearest-native-ab-laptop-20261103 study is finished. pin_sums.sh: regenerates SHA256SUMS (program files, env.sh with its wheel and overlay pins, pinned.env, data.sha256 and db.pins). README.md and PINS are not pinned.
# Fails (and writes nothing) while a listed file is missing, e.g. pinned.env before pin_wheels.sh ran.
H=$(cd "$(dirname "$0")" && pwd); cd "$H" || exit 1
files="env.sh wheelize.py fnn.py prep.sh run_ab.sh run_one.sh score.py dry.sh dry_report.py release.sh pin_sums.sh pin_wheels.sh dispatch.sh pinned.env data.sha256 db.pins"
for f in $files; do [ -s "$f" ] || { echo "pin_sums.sh: $f is missing or empty: SHA256SUMS not written" >&2; exit 1; }; done
sha256sum $files > SHA256SUMS.new && mv SHA256SUMS.new SHA256SUMS && echo "SHA256SUMS: $(wc -l < SHA256SUMS) files"

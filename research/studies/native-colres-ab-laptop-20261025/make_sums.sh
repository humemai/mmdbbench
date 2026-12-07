#!/usr/bin/env bash
# REMOVE WHEN: the native-colres-ab-laptop study is finished. make_sums.sh: write SHA256SUMS (checked at every start of run_ab.sh): the image copy, the scripts and the pins. Run again after ANY edit of a listed file, before the queue line is added.
H=$(cd "$(dirname "$0")" && pwd); B=$HOME/build-scratch/native-colres-ab
( sha256sum "$B/lib/libarcadedb.so" "$B/lib/libjvector-x86_64.so"; cd "$H" && for f in cr_ab.py tmpl_build.py score.py env.sh run_one.sh run_ab.sh prep.sh; do sha256sum "$H/$f"; done ) > "$H/SHA256SUMS.new" && mv "$H/SHA256SUMS.new" "$H/SHA256SUMS"

#!/usr/bin/env bash
H=$(cd "$(dirname "$0")" && pwd); cd $H
until [ -e chain.done ] || [ -e chain.stop ]; do sleep 30; done
python3 mkreadme.py
N=$HOME/repos/humemai/arcadedb-embedded-python/.notes
git -C $N add -f bench/repros/native-preview-20261022/README.md bench/repros/native-preview-20261022/mkreadme.py bench/repros/native-preview-20261022/finish.sh bench/repros/native-preview-20261022/chain.sh bench/repros/native-preview-20261022/parity_wheel.py bench/repros/native-preview-20261022/alias/sitecustomize.py bench/repros/native-preview-20261022/parity-wheel.tsv bench/repros/native-preview-20261022/auditwheel.out bench/repros/native-preview-20261022/wheel-build.out
git -C $N commit -q -m "native-preview: wheel build + parity against the installed wheel

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" 2>&1 | tail -1
echo FINISH_DONE > finish.done

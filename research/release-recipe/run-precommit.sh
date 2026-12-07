#!/bin/bash
cd $BUILD_SCRATCH/release-rehearsal-26101/prbranch || exit 1
mapfile -t FILES < <(git ls-files 'bindings/python/**' .github/workflows/test-python-bindings.yml .github/workflows/test-python-examples.yml)
echo "files: ${#FILES[@]}"
nice -n 10 taskset -c 4-5 uvx pre-commit run --files "${FILES[@]}"
echo "pre-commit rc=$?"

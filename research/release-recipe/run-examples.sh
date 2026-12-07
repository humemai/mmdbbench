#!/bin/bash
# Rehearsal of the "Download datasets" and "Run all examples" steps of test-python-examples.yml,
# extracted verbatim from the workflow, run against the official-26.10.1 wheel in venv-ex.
set -uo pipefail
R=$BUILD_SCRATCH/release-rehearsal-26101
cd $R/ex-run
export PATH=$R/venv-ex/bin:$PATH
export HF_HOME=$R/hf-cache
export EXAMPLES='0[1-9]_*.py 1[0-9]_*.py 2[0-9]_*.py'
export GITHUB_ENV=$R/ex-run/github_env.txt GITHUB_OUTPUT=$R/ex-run/github_output.txt GITHUB_STEP_SUMMARY=$R/ex-run/summary.txt
: > $GITHUB_ENV; : > $GITHUB_OUTPUT; : > $GITHUB_STEP_SUMMARY
bash $R/steps-download-datasets.sh
echo "download rc=$?"
export $(cat $GITHUB_ENV)
echo "SKIPPED_DATASETS=[$SKIPPED_DATASETS]"
bash $R/steps-run-all-examples.sh
echo "examples rc=$?"

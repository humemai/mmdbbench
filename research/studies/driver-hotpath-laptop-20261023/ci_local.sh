#!/usr/bin/env bash
# ci_local.sh (2026-11-04): the Python driver CI steps of ArcadeData/arcadedb-drivers (.github/workflows/ci-python.yml: ruff check,
# ruff format --check, mypy, check_codegen_skips.py, pytest) on the PR 109 head d364c11 in ~/build-scratch/drv109/wt-branch, because
# the repo's workflow runs for fork PRs wait for a maintainer's approval (action_required). Not run: the two regenerate-and-diff steps
# (the branch changes no generated code: `git diff --stat 1584a8c d364c11 -- python/packages/driver/src/arcadedb_driver/_generated` must be empty,
# checked below). Cores 8-15 via the MEASURE lane. Output: ci_local.out (this script's stdout), exit nonzero on any failure.
set -euo pipefail
W=$HOME/build-scratch/drv109/wt-branch
cd "$W"
[ "$(git rev-parse --short=7 HEAD)" = d364c11 ] || { echo "worktree is not at d364c11"; exit 2; }
[ -z "$(git diff --stat 1584a8c d364c11 -- python/packages/driver/src/arcadedb_driver/_generated python/packages/driver-grpc)" ] || { echo "generated code changed: run the regenerate steps too"; exit 2; }
cd python
uv python install 3.10
uv sync --frozen --python 3.10
uv run ruff check . ../scripts/check-licenses.py ../scripts/tests/test_check_licenses.py
uv run ruff format --check . ../scripts/check-licenses.py ../scripts/tests/test_check_licenses.py
uv run mypy
uv run python scripts/check_codegen_skips.py
uv run pytest -q 2>&1 | tail -5
echo "CI-LOCAL OK head $(git rev-parse --short=10 HEAD)"

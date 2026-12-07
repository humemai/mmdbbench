#!/usr/bin/env bash
# Light, git only. Clones/fetches datastax/jvector into ~/build-scratch/jvector-777,
# pins the PR #777 head and the PR base (merge base on main) as two worktrees.
set -euo pipefail
export SSH_AUTH_SOCK=${SSH_AUTH_SOCK:-/run/user/1000/gcr/.ssh}
HEAD_SHA=7fd3e46708b344db93975513dd6c19cff9f475e4
ROOT=$HOME/build-scratch/jvector-777
mkdir -p "$ROOT"
if [ ! -d "$ROOT/repo/.git" ]; then
  git clone --no-tags https://github.com/datastax/jvector.git "$ROOT/repo"
fi
git -C "$ROOT/repo" fetch --no-tags origin main '+pull/777/head:pr-777'
got=$(git -C "$ROOT/repo" rev-parse pr-777)
if [ "$got" != "$HEAD_SHA" ]; then
  echo "PR head moved: have $got, pinned $HEAD_SHA (re-pin before running)" >&2
  exit 3
fi
BASE_SHA=$(git -C "$ROOT/repo" merge-base "$HEAD_SHA" origin/main)
# worktrees: detached, exact SHAs
for pair in "head:$HEAD_SHA" "base:$BASE_SHA"; do
  name=${pair%%:*}; sha=${pair#*:}
  if [ -d "$ROOT/$name" ]; then
    git -C "$ROOT/$name" checkout --detach -q "$sha"
  else
    git -C "$ROOT/repo" worktree add --detach "$ROOT/$name" "$sha"
  fi
  echo "$name $(git -C "$ROOT/$name" rev-parse HEAD)"
done
printf '%s\n' "$BASE_SHA" > "$ROOT/BASE_SHA"
printf '%s\n' "$HEAD_SHA" > "$ROOT/HEAD_SHA"

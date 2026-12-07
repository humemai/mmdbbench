#!/usr/bin/env bash
# night3-hdb131: pin the humemdb checkout at a commit and prebuild its target, outside any timed run, then write
# config.env (the run reads it; never edit it by hand). Run it under the laptop's build wrapper:
#   flock ~/build-scratch/heavy-N.lock flock -s -w 60 ~/build-scratch/laptop-timed.lock nice -n 19 taskset -c 12-15 bash pin.sh <40-hex>
# Then refresh SHA256SUMS (sha256sum run_ab.sh config.env lanes_idle.py pin.sh > SHA256SUMS).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
commit="${1:?usage: pin.sh <40-hex commit>}"
[[ "$commit" =~ ^[0-9a-f]{40}$ ]] || { echo "not a 40-hex commit: $commit" >&2; exit 2; }
export PATH="$HOME/.cargo/bin:$PATH"
repo="$HOME/repos/humemai/humemdb"
tree="$HOME/build-scratch/night3/hdb131-pinned"
target="$HOME/build-scratch/night3/hdb131-pinned-target"
mkdir -p "$HOME/build-scratch/night3"
git -C "$repo" cat-file -e "${commit}^{commit}"
[ -d "$tree" ] || git -C "$repo" worktree add --detach "$tree" "$commit"
[ "$(git -C "$tree" rev-parse HEAD)" = "$commit" ] || { echo "$tree is not at $commit" >&2; exit 2; }
[ -z "$(git -C "$tree" status --porcelain)" ] || { echo "$tree has local changes" >&2; exit 2; }
(cd "$tree" && CARGO_TARGET_DIR="$target" cargo build --release --locked -p humemdb-overhead)
[ -x "$target/release/humemdb-overhead" ]
{
    printf '# night3-hdb131: the pinned humemdb checkout and its prebuilt target (written by pin.sh, not by hand)\n'
    printf 'N3_COMMIT=%s\nN3_TREE=%s\nN3_TARGET=%s\n' "$commit" "$tree" "$target"
} >"$HERE/config.env.new"
mv "$HERE/config.env.new" "$HERE/config.env"
echo "pinned $commit; binary sha256 $(sha256sum "$target/release/humemdb-overhead" | cut -d' ' -f1)"

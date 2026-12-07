#!/usr/bin/env bash
# REMOVE WHEN: the insert-many-temporal-ab-laptop study is finished. pin.sh: builds the A and B trees (prep.sh PIN=1) and writes their tree hashes into env.sh (run once, through quiet_build: it compiles the bridge class).
H=$(cd "$(dirname "$0")" && pwd); out=$(PIN=1 bash "$H/prep.sh") || { echo "pin: prep failed"; exit 1; }; echo "$out"
echo "$out" | while read -r k _ a _ b; do U=$(echo "$k" | tr a-z A-Z); sed -i "s/^WANT_TREE_${U}_A=.*/WANT_TREE_${U}_A=$a/; s/^WANT_TREE_${U}_B=.*/WANT_TREE_${U}_B=$b/" "$H/env.sh"; done
grep '^WANT_TREE' "$H/env.sh"

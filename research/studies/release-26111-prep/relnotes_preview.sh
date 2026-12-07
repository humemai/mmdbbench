#!/usr/bin/env bash
# relnotes_preview.sh: write the GitHub Release notes that scripts/release_notes.py would publish for 26.11.1, from a clean export of
# ArcadeData/arcadedb-python origin/main (read-only; the dry run reads the milestone and the tip of main). Output: ~/build-scratch/relnotes-26.11.1/notes.md
# and err.txt. MEASURE 0 queue line: it runs after the soak (alone on the laptop) has finished.
set -eu
REPO=$REPOS/humemai/arcadedb-python
D=$HOME/build-scratch/relnotes-26.11.1
git -C "$REPO" fetch -q origin
rm -rf "$D" && mkdir -p "$D/src"
git -C "$REPO" archive origin/main scripts | tar -x -C "$D/src"
cd "$D/src"
uv run --no-project python -I scripts/release_notes.py 26.11.1 --dry-run > "$D/notes.md" 2> "$D/err.txt"
echo "relnotes preview written: $(wc -l < "$D/notes.md") lines, $D/notes.md"

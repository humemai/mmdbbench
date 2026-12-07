#!/bin/bash
set -u
W=/tmp/claude-1000/-home-tk-repos-humemai/c98c887b-464e-493e-93b6-f187fc0f809b/scratchpad/audit
export UV_INDEX=https://download.pytorch.org/whl/cpu UV_INDEX_STRATEGY=unsafe-best-match
for plat in x86_64-unknown-linux-gnu aarch64-apple-darwin x86_64-pc-windows-msvc aarch64-unknown-linux-gnu; do
  if [ "$plat" = aarch64-apple-darwin ]; then np='numpy<2.0'; else np=numpy; fi
  printf '%s\n' torch "$np" requests sentence-transformers tqdm py7zr lxml > $W/ex-req.txt
  for py in 3.11 3.14; do
    echo "=== $plat py$py"
    uvx uv@0.12.0 pip compile $W/ex-req.txt --python-platform $plat --python-version $py --emit-index-annotation -q 2>&1 \
      | grep -A1 -E "^(torch|numpy|requests|sentence-transformers|lxml)==" | grep -v '^--' | paste - - | sed 's/ *\t */ /'
  done
done

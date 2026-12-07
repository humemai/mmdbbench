#!/usr/bin/env bash
# wait until the temp loop run (arg 1) is completed, then summarise it and the PR runs (other args)
R=ArcadeData/arcadedb-python
loop=$1; shift
st() { gh run view "$1" --repo $R --json status,conclusion -q '.status+" "+(.conclusion//"-")'; }
until [[ "$(st $loop)" == completed* ]]; do sleep 120; done
echo "loop run $loop: $(st $loop)"
for r in "$@"; do echo "run $r: $(st $r)"; done
gh run view $loop --repo $R --json jobs -q '.jobs[] | "\(.databaseId) \(.name) \(.status) \(.conclusion)"'
for j in $(gh run view $loop --repo $R --json jobs -q '.jobs[] | select(.name|startswith("Loop")) | .databaseId'); do
  echo "== job $j"; gh run view --job $j --repo $R --log 2>/dev/null | grep -a -E 'RESULT|FAILED|backend |wheel:' | sed 's/^[^\t]*\t[^\t]*\t//' | head -20
done

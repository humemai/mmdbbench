#!/bin/bash
set -u
W=/tmp/claude-1000/-home-tk-repos-humemai/c98c887b-464e-493e-93b6-f187fc0f809b/scratchpad/audit
cd $REPOS/humemai/arcadedb-embedded-python/.claude/worktrees/agent-a59b0c6b4cc90eaf3/bindings/python
UV="uvx uv@0.12.0"
for v in 3.11 3.14; do
  $UV pip compile pyproject.toml --extra test --extra vector --extra examples --extra arrow --extra pandas \
    --resolution lowest-direct --python-version $v -o $W/old-$v.txt -q
done
wc -l $W/old-*.txt
cat > $W/gen.py <<'PY'
import sys, tomllib
v = sys.argv[1]
p = tomllib.load(open("pyproject.toml", "rb"))["project"]
deps = list(p["dependencies"])
for extra in ("test", "vector", "examples", "arrow", "pandas"):
    deps += p["optional-dependencies"][extra]
print("# /// script")
print(f'# requires-python = "=={v}.*"')
print("# dependencies = [")
for d in deps:
    print('#   "' + d + '",')
print("# ]")
print("# [tool.uv]")
print('# resolution = "lowest-direct"')
print("# ///")
PY
python3 $W/gen.py 3.11 > $W/s311.py
head -8 $W/s311.py
$UV lock --script $W/s311.py 2>&1 | tail -3
$UV export --script $W/s311.py --no-hashes --no-annotate --no-header 2>&1 | head -60 > $W/new-3.11.txt
wc -l $W/new-3.11.txt
grep -v '^#' $W/old-3.11.txt | sed 's/ *#.*//' | sort > $W/o.txt
grep -v '^#' $W/new-3.11.txt | sed 's/ *;.*//' | sort > $W/n.txt
diff $W/o.txt $W/n.txt && echo SAME

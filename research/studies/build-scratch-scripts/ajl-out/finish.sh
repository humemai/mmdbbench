#!/usr/bin/env bash
# runs after job.sh: smoke test + ported tests against both wheels, sizes
set -uo pipefail
O=$BUILD_SCRATCH/ajl-out; T=$BUILD_SCRATCH/arcadedb-python-jre-trim
export PATH=$HOME/.local/bin:$PATH
taskset -pc 4,5,8-15 $$ >/dev/null
for v in baseline after; do
  w=$(ls $O/$v/*.whl); echo "=== $v: $w $(stat -c %s $w) bytes"
  python3 - "$w" <<'PY'
import sys, zipfile
z = zipfile.ZipFile(sys.argv[1]); info = z.infolist()
tot = sum(i.file_size for i in info)
def under(p): return sum(i.file_size for i in info if p in i.filename)
jars = [i for i in info if i.filename.endswith(".jar")]
print("members", len(info), "uncompressed", tot, "jars", len(jars), "jar bytes", sum(i.file_size for i in jars))
print("jre bytes", under("/jre/"), " jar names with jackson/snappy/commons-math3:", sorted(i.filename.rsplit("/",1)[1] for i in jars if any(k in i.filename for k in ("jackson","snappy","commons-math3"))))
PY
  echo "--- smoke ($v)"
  ( cd $T && uv run --no-project --python 3.12 --with "$w" python $O/smoke.py ) 2>&1 | tail -8
  echo "--- ported tests ($v)"
  ( cd $T && uv run --no-project --python 3.12 --with "$w" --with pytest --with numpy --with requests --with pyarrow --with pandas --with "psycopg[binary]" --with redis --with neo4j --with adbc-driver-postgresql \
      python -m pytest tests/test_jar_closure.py tests/test_server_packaging.py tests/test_build_scripts.py tests/test_jar_provenance.py tests/test_wheel_size.py -p no:cacheprovider -q 2>&1 | tail -25 )
done
echo "FINISHDONE $(date)"

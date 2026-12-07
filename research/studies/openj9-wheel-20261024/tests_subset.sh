#!/usr/bin/env bash
# tests_subset.sh : bindings tests subset (core, cypher, graph, vector, sql vector, jvm args) against Temurin wheel then Semeru wheel, same cores 4,5,8-15. Output: $OUT/<arm>.pytest ; done markers $OUT/<arm>.rc
set -u; B=$HOME/build-scratch/openj9; OUT=$B/tests-out; mkdir -p $OUT
TEM=$HOME/repos/humemai/arcadedb-embedded-python/benchmarks/experiments/docker-wheels/arcadedb_embedded-26.10.2-cp312-cp312-manylinux_2_34_x86_64.whl
SEM=$B/wheels/arcadedb_embedded-26.10.2-cp312-cp312-manylinux_2_34_x86_64.whl
FILES="test_core.py test_cypher.py test_graph.py test_vector.py test_vector_sql.py test_vector_delta_visibility.py test_vector_product_quantization.py test_jvm_args.py test_jvm.py test_concurrency.py"
for ARM in temurin semeru; do
  if [ $ARM = temurin ]; then WH=$TEM; else WH=$SEM; fi
  cd $B/tests-copy
  taskset -c 4,5,8-15 uv run --no-project --offline --python 3.12 --with numpy==2.5.0 --with JPype1==1.7.1 --with pytest --with "$WH" python -I -m pytest -q -p no:cacheprovider --maxfail=60 $FILES > $OUT/$ARM.pytest 2>&1
  echo $? > $OUT/$ARM.rc
done
echo done > $OUT/ALL.done

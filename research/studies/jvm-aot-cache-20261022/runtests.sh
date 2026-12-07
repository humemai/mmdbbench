#!/usr/bin/env bash
S=/tmp/claude-1000/-home-tk-repos-humemai/c98c887b-464e-493e-93b6-f187fc0f809b/scratchpad
cd $S/proj; T=$S/tpkg/tests
PYTHONPATH=$S/tpkg:$1 taskset -c 14-15 timeout 1500 uv run --with pytest --with numpy --with pandas --with pyarrow --with requests --with "psycopg[binary]" --with neo4j --with adbc-driver-postgresql --with adbc-driver-manager python -m pytest --rootdir=$S/tpkg -c $S/tpkg/pyproject.toml -p no:cacheprovider -q -rs --no-header -v $T/test_jvm.py $T/test_jar_closure.py $T/test_server.py $T/test_server_http_endpoints.py $T/test_server_wire_protocols.py $T/test_core.py $T/test_sparse_quantization_compact.py $T/test_graph_api.py > $2 2>&1
echo EXIT $? >> $2

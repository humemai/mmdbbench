#!/usr/bin/env bash
# REMOVE WHEN: see run_all.sh. Starts MY Neo4j (container v10565-neo4j, pinned 2026.08.1-community digest, cores 12-15, bolt 127.0.0.1:17698), runs issue559.jsonl, removes the container.
set -u; H=$(cd "$(dirname "$0")" && pwd); F=$H/../fresh-code-7f65a6e642-20261022
sed 's/17699/17698/g' $F/run_neo4j.py > $H/run_neo4j_17698.py
docker rm -f -v v10565-neo4j >/dev/null 2>&1
nice -n 10 docker run -d --name v10565-neo4j --cpuset-cpus 12-15 -m 1500m --memory-swap 1500m -p 127.0.0.1:17698:7687 -e NEO4J_AUTH=none \
  -e NEO4J_server_memory_heap_initial__size=512m -e NEO4J_server_memory_heap_max__size=512m -e NEO4J_server_memory_pagecache_size=128m \
  neo4j@sha256:e702d6b535d9d3ae01ee7b132ec87aa40e23d3f0ace82fbfc344e2048cb81960 > $H/logs/neo-container.txt 2>&1
for i in $(seq 1 60); do docker logs v10565-neo4j 2>&1 | grep -q 'Started\.' && break; sleep 5; done
(cd $H && taskset -c 12-15 nice -n 10 uv run --no-project --with neo4j python -I run_neo4j_17698.py issue559.jsonl logs/neo-issue559.jsonl > logs/neo-run.log 2>&1)
docker rm -f -v v10565-neo4j > /dev/null 2>&1
touch $H/logs/neo.done

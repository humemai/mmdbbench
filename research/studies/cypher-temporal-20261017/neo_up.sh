#!/usr/bin/env bash
# REMOVE WHEN: the temporal candidates are filed or dropped.
# starts (or reuses) MY Neo4j container ctd-neo4j (pinned image 2026.08.1-community digest from cypher-diff-20261017/neo_up.sh)
# on cores 12-15, Bolt on 127.0.0.1:17688, auth off. Stop it with: docker rm -f -v ctd-neo4j
if docker ps --format '{{.Names}}' | grep -qx ctd-neo4j; then echo up; exit 0; fi
docker rm -f -v ctd-neo4j >/dev/null 2>&1
nice -n 10 docker run -d --name ctd-neo4j --cpuset-cpus 12-15 -m 5g --memory-swap 5g -p 127.0.0.1:17688:7687 \
  -e NEO4J_AUTH=none -e NEO4J_server_memory_heap_initial__size=2g -e NEO4J_server_memory_heap_max__size=2g \
  -e NEO4J_server_memory_pagecache_size=1g \
  neo4j@sha256:e702d6b535d9d3ae01ee7b132ec87aa40e23d3f0ace82fbfc344e2048cb81960

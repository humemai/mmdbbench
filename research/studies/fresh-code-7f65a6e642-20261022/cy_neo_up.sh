#!/usr/bin/env bash
# REMOVE WHEN: see run.sh. Starts MY small Neo4j (pinned 2026.08.1-community digest) hunt-neo4j on cores 12-15, bolt 127.0.0.1:17699. Remove with: docker rm -f -v hunt-neo4j
docker ps --format '{{.Names}}' | grep -qx hunt-neo4j && { echo up; exit 0; }
docker rm -f -v hunt-neo4j >/dev/null 2>&1
nice -n 10 docker run -d --name hunt-neo4j --cpuset-cpus 12-15 -m 1500m --memory-swap 1500m -p 127.0.0.1:17699:7687 -e NEO4J_AUTH=none \
  -e NEO4J_server_memory_heap_initial__size=512m -e NEO4J_server_memory_heap_max__size=512m -e NEO4J_server_memory_pagecache_size=128m \
  neo4j@sha256:e702d6b535d9d3ae01ee7b132ec87aa40e23d3f0ace82fbfc344e2048cb81960

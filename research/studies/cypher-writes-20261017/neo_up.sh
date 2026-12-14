#!/usr/bin/env bash
# REMOVE WHEN: the cypher-writes candidates are filed or dropped.
# starts (or reuses) MY Neo4j container cwrite-neo4j (image pinned as in cypher-diff) on cores 12-15, Bolt 127.0.0.1:17688, auth off
if docker ps --format '{{.Names}}' | grep -qx cwrite-neo4j; then echo up; exit 0; fi
docker rm -f -v cwrite-neo4j >/dev/null 2>&1
nice -n 10 docker run -d --name cwrite-neo4j --cpuset-cpus ${ARC_CPUS:-12-15} -m 3g --memory-swap 3g -p 127.0.0.1:17688:7687 \
  -e NEO4J_AUTH=none -e NEO4J_server_memory_heap_initial__size=1g -e NEO4J_server_memory_heap_max__size=1g \
  -e NEO4J_server_memory_pagecache_size=256m \
  neo4j@sha256:e702d6b535d9d3ae01ee7b132ec87aa40e23d3f0ace82fbfc344e2048cb81960

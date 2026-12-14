#!/usr/bin/env bash
# starts (or reuses) the Neo4j container (pinned image 2026.08.1-community) on cores 12-15, Bolt on 127.0.0.1:17687, auth off
if docker ps --format '{{.Names}}' | grep -qx cdiff-neo4j; then echo up; exit 0; fi
docker rm -f -v cdiff-neo4j >/dev/null 2>&1
nice -n 10 docker run -d --name cdiff-neo4j --cpuset-cpus ${ARC_CPUS:-12-15} -m 6g --memory-swap 6g -p 127.0.0.1:17687:7687 \
  -e NEO4J_AUTH=none -e NEO4J_server_memory_heap_initial__size=2g -e NEO4J_server_memory_heap_max__size=2g \
  -e NEO4J_server_memory_pagecache_size=1g -e NEO4J_dbms_security_procedures_unrestricted= \
  neo4j@sha256:e702d6b535d9d3ae01ee7b132ec87aa40e23d3f0ace82fbfc344e2048cb81960

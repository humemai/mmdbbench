#!/usr/bin/env bash
S=/tmp/claude-1000/-home-tk-repos-humemai/abf075fb-1ac0-4818-b275-508b780acf16/scratchpad/radar
: > $S/gh_hits.txt
for q in "TPC-H" "aggregate group by slow" "full scan aggregation" "columnar" "vectorized" "LSM_VECTOR build" "vector index build time" "vectorNeighbors latency" "OpenCypher aggregation" "degree count slow" "3-hop traversal" "variable length traversal" "point read latency" "JPype overhead" "one-row transaction latency" "commit latency fsync" "graph_batch ingest" "bulk load slow" "native image slower" "GraalVM native performance" "insert_columns" "triangle count" "ladybug" "duckdb"; do
  for repo in ArcadeData/arcadedb ArcadeData/arcadedb-python; do
    gh issue list --repo $repo --state all --limit 12 --search "$q" --json number,title,state 2>/dev/null | python3 -c "
import sys,json
q=sys.argv[1]; repo=sys.argv[2]
for i in json.load(sys.stdin): print(f'{repo.split(\"/\")[1]}#{i[\"number\"]} {i[\"state\"][:1]} [{q}] {i[\"title\"][:95]}')
" "$q" "$repo"
  done
done | sort -u -t' ' -k1,1 >> $S/gh_hits.txt
wc -l $S/gh_hits.txt

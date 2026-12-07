#!/usr/bin/env bash
# REMOVE WHEN: the index differential (2026-10-20) is read. Builds /s/arc-db-idx from the same data with secondary NOTUNIQUE indexes (IDX)
# on 58e00054b1, runs the four query sets of out-58e00054b1 on it (cores 14-15), outputs out-idx-58e00054b1/<set>.arc.jsonl; compare with
# compare_idx.py against the plain arm's out-58e00054b1/<set>.arc.jsonl (same build, same data, same queries).
set -u; F=$(cd "$(dirname "$0")" && pwd); S=$HOME/build-scratch/cypher-diff; cd "$F"
export LIB=$HOME/build-scratch/jars-${SHA:-58e00054b1}/arcadedb-lib ARC_CPUS=14-15
export IDX="${IDXSQL:-CREATE INDEX ON N (i) NOTUNIQUE; CREATE INDEX ON N (g) NOTUNIQUE; CREATE INDEX ON N (f) NOTUNIQUE; CREATE INDEX ON N (s) NOTUNIQUE; CREATE INDEX ON N (b) NOTUNIQUE; CREATE INDEX ON Person (age) NOTUNIQUE; CREATE INDEX ON Person (city) NOTUNIQUE; CREATE INDEX ON Person (firstName) NOTUNIQUE; CREATE INDEX ON R (w) NOTUNIQUE; CREATE INDEX ON KNOWS (since) NOTUNIQUE}"
O=${OUT:-out-idx-58e00054b1}; mkdir -p "$O"
rm -rf "$S/arc-db-idx"; ./arc.sh build /s/arc-db-idx /s/data > "$O/build.log" 2>&1 || { echo BUILD-FAILED; tail -5 "$O/build.log"; exit 1; }
export IDX=""
for p in main:queries sem:queries_sem r2:queries_r2 y:queries_y; do
  cp "out-58e00054b1/${p#*:}.jsonl" "$S/work/_qi.jsonl"
  ./arc.sh run /s/arc-db-idx /s/work/_qi.jsonl /s/work/_ri.jsonl > "$O/${p%:*}.arc.log" 2>&1; cp "$S/work/_ri.jsonl" "$O/${p%:*}.arc.jsonl"; echo "${p%:*} $(wc -l < "$O/${p%:*}.arc.jsonl")"
done
echo IDX-RUN-DONE

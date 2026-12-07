#!/usr/bin/env bash
# Greps the benchmark's ArcadeDB code paths for the shapes of the findings. Output: out/ours-grep.txt
N=$(pwd); B=$REPOS/humemai/arcadedb-embedded-python/benchmarks
cd $B
{
echo "### F1 range partner: two range conditions on one indexed property where the second bound is not a constant (indexes the benchmark creates)"
grep -rn "CREATE INDEX" --include=*.py experiments | grep -i -E "arcadedb|db.command|_cmd|\"sql\"" | grep -v -i -E "duckdb|sqlite|postgres|surreal|mongo|cx.execute|cur.execute" | cut -c1-200
echo "--- SQL range conditions on l_shipdate (the one indexed range column in the tabular lane)"
grep -n "l_shipdate" experiments/l1_tpc.py | sed -n 1,12p | cut -c1-200
echo
echo "### F2/F5 IN with a single scalar parameter or a subquery: every ArcadeDB SQL statement with IN"
grep -rn -E "(WHERE|AND|OR) +[A-Za-z_.]+ +IN +[\[(:?]" --include=*.py experiments | grep -v -E "MATCH|CYPHER|SEARCH|ANY\(|pg_extension|execute\(f\"DELETE FROM t WHERE|tbl.delete" | cut -c1-200
echo "--- IN (SELECT"
grep -rn -i "IN (SELECT" --include=*.py experiments || echo "none"
echo
echo "### F3 NULL_STRATEGY / composite SKIP indexes"
grep -rn -i "NULL_STRATEGY" --include=*.py experiments || echo "no NULL_STRATEGY in the benchmark"
grep -rn -E "CREATE INDEX ON [A-Za-z]+ \([A-Za-z_]+, " --include=*.py experiments | cut -c1-200 || true
echo
echo "### F4 FLOAT-typed properties with an LSM index, and DELETE on them"
grep -rn -E "PROPERTY [A-Za-z.]+ FLOAT\b" --include=*.py experiments || echo "no scalar FLOAT property in the benchmark"
echo
echo "### F6 HASH indexes"
grep -rn -i -E "_HASH|HASH INDEX" --include=*.py experiments | grep -v -i -E "hash join|hashlib|md5|sha" | cut -c1-200 || true
echo "(none above means no HASH index is created)"
} > $N/out/ours-grep.txt 2>&1

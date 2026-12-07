#!/usr/bin/env python3
"""DuckDB reference for LSQB q5 and q8 on an exported slice, the SQL of validity-20261004/scripts/lsqb_ref.py.

    taskset -c 6-7 uv run --no-project --with duckdb==1.5.4 python ref_q58.py DATA_DIR
"""
import sys

import duckdb

D = sys.argv[1]
cx = duckdb.connect()
cx.execute("SET threads=2; SET memory_limit='3GB'")
cx.execute(f"CREATE TABLE mv AS SELECT column0 AS label, column1::BIGINT AS id FROM read_csv('{D}/msg_vertices.tsv', delim='\t', header=false)")
cx.execute(f"CREATE TABLE e AS SELECT column0 AS rel, column1 AS sl, column2 AS dl, column3::BIGINT AS s, column4::BIGINT AS d "
           f"FROM read_csv('{D}/msg_edges.tsv', delim='\t', header=false)")
for rel in ("REPLY_OF", "HAS_TAG"):
    cx.execute(f"CREATE VIEW {rel.lower()} AS SELECT * FROM e WHERE rel = '{rel}'")
q5 = cx.execute("""SELECT count(*) FROM has_tag t1 JOIN reply_of r ON r.d = t1.s AND r.sl = 'Comment'
        JOIN has_tag t2 ON t2.s = r.s AND t2.sl = 'Comment' WHERE t1.d <> t2.d""").fetchone()[0]
q8 = cx.execute("""SELECT count(*) FROM has_tag t1 JOIN reply_of r ON r.d = t1.s AND r.sl = 'Comment'
        JOIN has_tag t2 ON t2.s = r.s AND t2.sl = 'Comment'
        WHERE t1.d <> t2.d AND NOT EXISTS (SELECT 1 FROM has_tag t3 WHERE t3.s = r.s AND t3.d = t1.d)""").fetchone()[0]
print(f"{D}: duckdb {duckdb.__version__} q5 {q5} q8 {q8}")

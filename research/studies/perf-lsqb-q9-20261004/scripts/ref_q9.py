#!/usr/bin/env python3
"""DuckDB reference for LSQB q6 and q9 on an exported slice (export_lsqb.py), openCypher semantics.

Undirected -[:KNOWS]- matches each stored KNOWS edge in both orientations; edges whose endpoint is not a loaded vertex
of the declared label are dropped (what the Java loader and the lane's build_messages do). The same SQL as
validity-20261004/scripts/lsqb_ref.py.

    taskset -c 6-7 uv run --no-project --with duckdb==1.5.4 python ref_q9.py DATA_DIR
"""
import sys

import duckdb

D = sys.argv[1]
cx = duckdb.connect()
cx.execute("SET threads=2; SET memory_limit='3GB'")
cx.execute(f"CREATE TABLE person AS SELECT column0::BIGINT AS id FROM read_csv('{D}/persons.tsv', delim='\t', header=false, quote='')")
cx.execute(f"CREATE TABLE knows AS SELECT column0::BIGINT AS s, column1::BIGINT AS d FROM read_csv('{D}/knows.tsv', delim='\t', header=false)")
cx.execute(f"CREATE TABLE mv AS SELECT column0 AS label, column1::BIGINT AS id FROM read_csv('{D}/msg_vertices.tsv', delim='\t', header=false)")
cx.execute(f"CREATE TABLE me AS SELECT column0 AS rel, column1 AS sl, column2 AS dl, column3::BIGINT AS s, column4::BIGINT AS d "
           f"FROM read_csv('{D}/msg_edges.tsv', delim='\t', header=false)")
cx.execute("""CREATE TABLE hi AS SELECT me.s, me.d FROM me JOIN person p ON p.id = me.s
              JOIN (SELECT id FROM mv WHERE label = 'Tag') t ON t.id = me.d WHERE me.rel = 'HAS_INTEREST'""")
cx.execute("""CREATE VIEW kn AS SELECT k.s AS a, k.d AS b FROM knows k JOIN person p1 ON p1.id = k.s JOIN person p2 ON p2.id = k.d
              UNION ALL SELECT k.d, k.s FROM knows k JOIN person p1 ON p1.id = k.s JOIN person p2 ON p2.id = k.d""")
q6 = cx.execute("SELECT count(*) FROM kn k1 JOIN kn k2 ON k2.a = k1.b JOIN hi ON hi.s = k2.b WHERE k1.a <> k2.b").fetchone()[0]
q9 = cx.execute("""SELECT count(*) FROM kn k1 JOIN kn k2 ON k2.a = k1.b JOIN hi ON hi.s = k2.b
                   WHERE k1.a <> k2.b AND NOT EXISTS (SELECT 1 FROM kn k3 WHERE k3.a = k1.a AND k3.b = k2.b)""").fetchone()[0]
paths = cx.execute("SELECT count(*) FROM kn k1 JOIN kn k2 ON k2.a = k1.b WHERE k1.a <> k2.b").fetchone()[0]
print(f"{D}: duckdb {duckdb.__version__} persons {cx.execute('SELECT count(*) FROM person').fetchone()[0]} "
      f"knows {cx.execute('SELECT count(*) FROM knows').fetchone()[0]} has_interest {cx.execute('SELECT count(*) FROM hi').fetchone()[0]} "
      f"two_hop_paths {paths} q6 {q6} q9 {q9}")

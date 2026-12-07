"""Trusted helper that runs INSIDE the sandbox with the arm's own library: build a store (empty, schema only, seeded), read its state,
probe a schema. It is the only code besides the model's script that touches a store. Standard library plus the arm's library only.

  python pyapi_ops.py KIND OP STORE [ARGS]
  KIND sqlite3 | duckdb | ladybug | arcadedb
  OP   empty                  a store with no tables or types
       schema                 the 8 types of the study, no rows
       seed SEED_JSON         schema and rows
       state OUT [TABLES]     the rows of the tables (all 8 by default) as JSON in OUT; a table that cannot be read gets an error entry
       probe OUT              the schema probe of task S2
Exit code 0 when the op ran; the content of OUT says what it found.
"""
import json
import sys

VERTS = {"Person": [("id", "int"), ("name", "str"), ("role", "str")], "Topic": [("id", "int"), ("name", "str")],
         "Memory": [("id", "int"), ("content", "str"), ("kind", "str"), ("importance", "int"), ("created", "str")],
         "Fact": [("id", "int"), ("attribute", "str"), ("detail", "str"), ("valid_from", "str"), ("valid_to", "str")]}
EDGES = {"MENTIONS": ("Memory", "Person"), "ABOUT": ("Memory", "Topic"), "DESCRIBES": ("Fact", "Person"), "SUPERSEDES": ("Fact", "Fact")}
ALL = list(VERTS) + list(EDGES)
SQL_TYPES = {"sqlite3": {"int": "INTEGER", "str": "TEXT"}, "duckdb": {"int": "INTEGER", "str": "VARCHAR"}}
ADB_TYPES = {"int": "INTEGER", "str": "STRING", "id": "LONG"}
LBUG_TYPES = {"int": "INT64", "str": "STRING"}


def norm(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, float) and v == int(v):
        return int(v)
    return v


def rel_ddl(kind):
    ty = SQL_TYPES[kind]
    out = []
    for t, cols in VERTS.items():
        out.append(f"CREATE TABLE {t} ({', '.join(c + ' ' + ty[k] + (' PRIMARY KEY' if c == 'id' else '') for c, k in cols)})")
    for e in EDGES:
        out.append(f"CREATE TABLE {e} (source_id INTEGER, target_id INTEGER)")
    return out


def lbug_ddl():
    out = []
    for t, cols in VERTS.items():
        out.append(f"CREATE NODE TABLE {t}({', '.join(c + ' ' + LBUG_TYPES[k] for c, k in cols)}, PRIMARY KEY (id))")
    for e, (s, d) in EDGES.items():
        out.append(f"CREATE REL TABLE {e}(FROM {s} TO {d})")
    return out


# ------------------------------------------------------------------------------------------------ sqlite3 and duckdb
def rel_connect(kind, store):
    if kind == "sqlite3":
        import sqlite3
        return sqlite3.connect(store)
    import duckdb
    return duckdb.connect(store)


def rel_create(kind, store, seed):
    con = rel_connect(kind, store)
    for stmt in rel_ddl(kind):
        con.execute(stmt)
    if seed:
        for t, cols in VERTS.items():
            con.executemany(f"INSERT INTO {t} VALUES ({', '.join('?' * len(cols))})", seed[t])
        for e in EDGES:
            con.executemany(f"INSERT INTO {e} VALUES (?, ?)", seed[e])
    if kind == "sqlite3":
        con.commit()
    con.close()


def rel_state(kind, store, tables):
    con = rel_connect(kind, store)
    out = {}
    for t in tables:
        try:
            cols = [c for c, _ in VERTS[t]] if t in VERTS else ["source_id", "target_id"]
            out[t] = [[norm(x) for x in r] for r in con.execute(f"SELECT {', '.join(cols)} FROM {t}").fetchall()]
        except Exception as e:  # noqa: BLE001
            out[t] = {"error": f"{type(e).__name__}: {str(e)[:200]}"}
    con.close()
    return out


def rel_probe(kind, store):
    con = rel_connect(kind, store)
    steps = {}

    def step(name, fn, expect_fail=False):
        try:
            fn()
            steps[name] = "refused-missing" if expect_fail else "ok"
        except Exception as e:  # noqa: BLE001
            steps[name] = "refused" if expect_fail else f"error {type(e).__name__}: {str(e)[:160]}"
    step("person1", lambda: con.execute("INSERT INTO Person (id, name, role) VALUES (1, 'a', 'x')"))
    step("person2", lambda: con.execute("INSERT INTO Person (id, name, role) VALUES (2, 'b', 'y')"))
    step("memory1", lambda: con.execute("INSERT INTO Memory (id, content, kind, importance, created) VALUES (1, 'm', 'note', 3, '2026-01-01')"))
    step("link", lambda: con.execute("INSERT INTO MENTIONS (source_id, target_id) VALUES (1, 1)"))
    step("dup_person", lambda: con.execute("INSERT INTO Person (id, name, role) VALUES (1, 'c', 'z')"), True)
    step("dup_memory", lambda: con.execute("INSERT INTO Memory (id, content, kind, importance, created) VALUES (1, 'n', 'note', 3, '2026-01-02')"), True)
    if kind == "sqlite3":
        con.commit()
    steps["counts"] = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ("Person", "Memory", "MENTIONS")}
    con.close()
    return steps


# ------------------------------------------------------------------------------------------------ ladybug
def lbug_open(store):
    import ladybug
    db = ladybug.Database(store)
    return db, ladybug.Connection(db)


def lbug_create(store, seed):
    db, conn = lbug_open(store)
    for stmt in lbug_ddl():
        conn.execute(stmt)
    if seed:
        for t, cols in VERTS.items():
            props = ", ".join(f"{c}: ${c}" for c, _ in cols)
            for row in seed[t]:
                conn.execute(f"CREATE (:{t} {{{props}}})", {c: v for (c, _), v in zip(cols, row)})
        for e, (s, d) in EDGES.items():
            for a, b in seed[e]:
                conn.execute(f"MATCH (x:{s} {{id: $a}}), (y:{d} {{id: $b}}) CREATE (x)-[:{e}]->(y)", {"a": a, "b": b})
    conn.close()
    db.close()


def lbug_state(store, tables):
    db, conn = lbug_open(store)
    out = {}
    for t in tables:
        try:
            if t in VERTS:
                cols = [c for c, _ in VERTS[t]]
                q = f"MATCH (n:{t}) RETURN {', '.join('n.' + c for c in cols)}"
            else:
                s, d = EDGES[t]
                q = f"MATCH (a:{s})-[:{t}]->(b:{d}) RETURN a.id, b.id"
            out[t] = [[norm(x) for x in r] for r in conn.execute(q).get_all()]
        except Exception as e:  # noqa: BLE001
            out[t] = {"error": f"{type(e).__name__}: {str(e)[:200]}"}
    conn.close()
    db.close()
    return out


def lbug_probe(store):
    db, conn = lbug_open(store)
    steps = {}

    def step(name, q, expect_fail=False):
        try:
            conn.execute(q)
            steps[name] = "refused-missing" if expect_fail else "ok"
        except Exception as e:  # noqa: BLE001
            steps[name] = "refused" if expect_fail else f"error {type(e).__name__}: {str(e)[:160]}"
    step("person1", "CREATE (:Person {id: 1, name: 'a', role: 'x'})")
    step("person2", "CREATE (:Person {id: 2, name: 'b', role: 'y'})")
    step("memory1", "CREATE (:Memory {id: 1, content: 'm', kind: 'note', importance: 3, created: '2026-01-01'})")
    step("link", "MATCH (m:Memory {id: 1}), (p:Person {id: 1}) CREATE (m)-[:MENTIONS]->(p)")
    step("dup_person", "CREATE (:Person {id: 1, name: 'c', role: 'z'})", True)
    step("dup_memory", "CREATE (:Memory {id: 1, content: 'n', kind: 'note', importance: 3, created: '2026-01-02'})", True)
    steps["counts"] = {"Person": conn.execute("MATCH (n:Person) RETURN count(*)").get_all()[0][0],
                       "Memory": conn.execute("MATCH (n:Memory) RETURN count(*)").get_all()[0][0],
                       "MENTIONS": conn.execute("MATCH (:Memory)-[r:MENTIONS]->(:Person) RETURN count(*)").get_all()[0][0]}
    conn.close()
    db.close()
    return steps


# ------------------------------------------------------------------------------------------------ arcadedb (both wheels, strict or auto)
def adb_create(store, seed):
    import arcadedb
    with arcadedb.create_database(store) as db:
        if seed is None:
            return
        for t, cols in VERTS.items():
            db.command("sql", f"CREATE VERTEX TYPE {t}")
            for c, k in cols:
                db.command("sql", f"CREATE PROPERTY {t}.{c} {ADB_TYPES['id' if c == 'id' else k]}")
            db.command("sql", f"CREATE INDEX ON {t} (id) UNIQUE")
        for e in EDGES:
            db.command("sql", f"CREATE EDGE TYPE {e}")
        if seed == "schema":
            return
        with db.transaction():
            for t, cols in VERTS.items():
                for row in seed[t]:
                    named = [(c, v) for (c, _), v in zip(cols, row) if v is not None]
                    db.command("sql", f"CREATE VERTEX {t} SET " + ", ".join(f"{c} = ?" for c, _ in named), *[v for _, v in named])
            for e, (s, d) in EDGES.items():
                for a, b in seed[e]:
                    db.command("sql", f"CREATE EDGE {e} FROM (SELECT FROM {s} WHERE id = ?) TO (SELECT FROM {d} WHERE id = ?)", a, b)


def adb_state(store, tables):
    import arcadedb
    out = {}
    with arcadedb.open_database(store) as db:
        for t in tables:
            try:
                if t in VERTS:
                    cols = [c for c, _ in VERTS[t]]
                    rows = db.query("sql", f"SELECT {', '.join(cols)} FROM {t}").to_list()
                    out[t] = [[norm(r.get(c)) for c in cols] for r in rows]
                else:
                    rows = db.query("sql", f"SELECT out.id AS s, in.id AS d FROM {t}").to_list()
                    out[t] = [[norm(r.get("s")), norm(r.get("d"))] for r in rows]
            except Exception as e:  # noqa: BLE001
                out[t] = {"error": f"{type(e).__name__}: {str(e)[:200]}"}
    return out


def adb_probe(store):
    import arcadedb
    steps = {}
    with arcadedb.open_database(store) as db:
        def step(name, stmt, *params, expect_fail=False):
            try:
                with db.transaction():
                    db.command("sql", stmt, *params)
                steps[name] = "refused-missing" if expect_fail else "ok"
            except Exception as e:  # noqa: BLE001
                steps[name] = "refused" if expect_fail else f"error {type(e).__name__}: {str(e)[:160]}"
        step("person1", "CREATE VERTEX Person SET id = 1, name = 'a', role = 'x'")
        step("person2", "CREATE VERTEX Person SET id = 2, name = 'b', role = 'y'")
        step("memory1", "CREATE VERTEX Memory SET id = 1, content = 'm', kind = 'note', importance = 3, created = '2026-01-01'")
        step("link", "CREATE EDGE MENTIONS FROM (SELECT FROM Memory WHERE id = 1) TO (SELECT FROM Person WHERE id = 1)")
        step("dup_person", "CREATE VERTEX Person SET id = 1, name = 'c', role = 'z'", expect_fail=True)
        step("dup_memory", "CREATE VERTEX Memory SET id = 1, content = 'n', kind = 'note', importance = 3, created = '2026-01-02'", expect_fail=True)
        cnt = {}
        for t in ("Person", "Memory", "MENTIONS"):
            try:
                cnt[t] = db.query("sql", f"SELECT count(*) AS c FROM {t}").first().get("c")
            except Exception as e:  # noqa: BLE001
                cnt[t] = f"error {type(e).__name__}"
        steps["counts"] = cnt
    return steps


# ------------------------------------------------------------------------------------------------ main
def main():
    kind, op, store = sys.argv[1], sys.argv[2], sys.argv[3]
    args = sys.argv[4:]
    if op in ("empty", "schema", "seed"):
        seed = json.load(open(args[0])) if op == "seed" else None
        if op == "empty":
            seed = None
        want = seed if op == "seed" else ("schema" if op == "schema" else None)
        if kind in ("sqlite3", "duckdb"):
            if op == "empty":
                rel_connect(kind, store).close()
            else:
                rel_create(kind, store, seed)
        elif kind == "ladybug":
            if op == "empty":
                db, conn = lbug_open(store)
                conn.close()
                db.close()
            else:
                lbug_create(store, seed)
        else:
            adb_create(store, want if op != "empty" else None)
        return
    out_path = args[0]
    if op == "state":
        tables = args[1].split(",") if len(args) > 1 and args[1] else ALL
        res = (rel_state(kind, store, tables) if kind in ("sqlite3", "duckdb") else lbug_state(store, tables) if kind == "ladybug"
               else adb_state(store, tables))
    elif op == "probe":
        res = rel_probe(kind, store) if kind in ("sqlite3", "duckdb") else lbug_probe(store) if kind == "ladybug" else adb_probe(store)
    else:
        raise SystemExit(f"unknown op {op}")
    with open(out_path, "w") as f:
        json.dump(res, f)


if __name__ == "__main__":
    main()
    sys.stdout.flush()
